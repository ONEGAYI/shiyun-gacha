package com.suian.shiyungacha

/** 一盘只有一份顶点、落影和姿态。纹理可以缺失；缺图时保留槽本身的顶点色。 */
internal class PackTray(
    val bytes: ByteArray,
    private val directory: String,
    private val owner: ResourcePack,
) {
    val mesh = TrayGLMesh.read(bytes)

    fun texture(slot: TraySlot): ByteArray? {
        if (!slot.mapped) return null
        val path = directory + "textures/" + slot.name + ".png"
        return if (path in owner.paths) owner.bytes(path) else null
    }
}

internal fun PackLibrary.tray(foodId: String?): PackTray? {
    if (foodId == null) return null
    val directory = "assets/" + foodId.replace(":food/", "/food/") + "/"
    val path = directory + "model.tray"
    val pack = provider(path) ?: return null
    return PackTray(pack.bytes(path), directory, pack)
}

// #6 合入时删除：#5 分支还没有按完整路径取来源的成员方法。
private fun PackLibrary.provider(path: String): ResourcePack? =
    if (foods.values.any { path == it.directory + "model.tray" } ||
        LegacyFoods.menuZipV1.any { path == "assets/shiyun/food/" +
            LegacyFoods.foodId(it.key)!!.substringAfter('/') + "/model.tray" })
        packs.firstOrNull { path in it.paths } else null
