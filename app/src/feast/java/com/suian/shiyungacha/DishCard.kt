package com.suian.shiyungacha

import java.nio.charset.CharacterCodingException

/** 无模型菜品的签号可直接还原菜名，不依赖当前奖池或额外字典。 */
@OptIn(ExperimentalStdlibApi::class)
internal object DishCard {
    private const val PREFIX = "card_"
    private const val SNAPSHOT = "card2_"
    private const val LIBRARY = "card3_"

    fun key(title: String): String = PREFIX + title.encodeToByteArray().toHexString()

    // 旧原型按名称存签；家庭菜单另带身份和照片快照。三个字段分别编码，不占用菜名标点。
    fun key(id: String, title: String, photo: String? = null): String =
        listOf(id, title, photo.orEmpty()).joinToString("_", prefix = SNAPSHOT) {
            it.encodeToByteArray().toHexString()
        }

    // 包内签面只靠餐品引用解析，不把私有路径当用户照片写进快照。
    fun key(seat: OrderSeat): String {
        val foodId = seat.foodId ?: return key(seat.dishId, seat.name, seat.photo)
        return listOf(seat.dishId, seat.name, foodId).joinToString("_", prefix = LIBRARY) {
            it.encodeToByteArray().toHexString()
        }
    }

    data class Face(val title: String, val id: String? = null, val photo: String? = null, val foodId: String? = null)

    fun title(key: String) = face(key)?.title
    fun id(key: String) = face(key)?.id
    fun photo(key: String) = face(key)?.photo

    fun face(key: String): Face? {
        if (key.startsWith(PREFIX)) return read(key.substring(PREFIX.length))?.let { Face(it) }
        val fromPack = key.startsWith(LIBRARY)
        if (!fromPack && !key.startsWith(SNAPSHOT)) return null
        val fields = key.substring(SNAPSHOT.length).split('_')
        if (fields.size != 3) return null
        val title = read(fields[1]) ?: return null
        val id = read(fields[0]) ?: return null
        if (fromPack) return Face(title, id, foodId = read(fields[2]) ?: return null)
        val photo = if (fields[2].isEmpty()) null else read(fields[2]) ?: return null
        return Face(title, id, photo)
    }

    private fun read(hex: String): String? {
        if (hex.isEmpty() || hex.length % 2 != 0 || hex.any { it !in "0123456789abcdef" }) return null
        return try {
            hex.hexToByteArray().decodeToString(throwOnInvalidSequence = true)
        } catch (_: CharacterCodingException) {
            null
        }
    }
}
