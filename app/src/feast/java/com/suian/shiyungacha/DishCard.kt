package com.suian.shiyungacha

import java.nio.charset.CharacterCodingException

/** 无模型菜品的签号可直接还原菜名，不依赖当前奖池或额外字典。 */
@OptIn(ExperimentalStdlibApi::class)
internal object DishCard {
    private const val PREFIX = "card_"

    fun key(title: String): String = PREFIX + title.encodeToByteArray().toHexString()

    fun title(key: String): String? {
        if (!key.startsWith(PREFIX)) return null
        val hex = key.substring(PREFIX.length)
        if (hex.isEmpty() || hex.length % 2 != 0 || hex.any { it !in "0123456789abcdef" }) return null
        return try {
            hex.hexToByteArray().decodeToString(throwOnInvalidSequence = true)
        } catch (_: CharacterCodingException) {
            null
        }
    }
}
