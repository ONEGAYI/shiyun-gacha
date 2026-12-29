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
    val directory = foodDirectory(foodId)
    val path = directory + "model.tray"
    val pack = provider(path) ?: return null
    return PackTray(pack.bytes(path), directory, pack)
}
