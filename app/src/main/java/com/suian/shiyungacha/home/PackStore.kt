package com.suian.shiyungacha

import java.io.Closeable
import java.io.File
import java.io.InputStream
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.UUID

/** 安装结果的只读视图。只有定义注册餐品；素材不改写菜单、照片目录和抽取规则。 */
internal class PackLibrary(val packs: List<ResourcePack> = emptyList()) {
    val foods = packs.flatMap { it.foods.values }.associateBy { it.id }
    private val sources = packs.flatMap { pack -> pack.foods.keys.map { it to pack } }.toMap()

    fun source(foodId: String?) = sources[foodId]

    fun preview(foodId: String): ByteArray? {
        val food = foods[foodId] ?: return null
        val pack = sources.getValue(foodId)
        val path = food.directory + "preview.webp"
        return if (path in pack.paths) pack.bytes(path) else null
    }

    fun checkNew(pack: ResourcePack) {
        if (packs.any { it.manifest.id == pack.manifest.id })
            throw PackError("已安装 " + pack.manifest.id + "，暂不替换，请选择其他资源包")
        val builtIn = LegacyFoods.menuZipV1.mapNotNull { LegacyFoods.foodId(it.key) }
        pack.foods.keys.firstOrNull { it in foods || it in builtIn }?.let {
            throw PackError("菜品库已有 $it，暂不覆盖，请检查餐品 ID")
        }
    }
}

/** 待确认的文件不会被 open() 发现。取消、离开页面或确认时释放，不记录外部 URI。 */
internal class PackReview internal constructor(val pack: ResourcePack) : Closeable {
    override fun close() { pack.file.delete() }
}

internal class PackStore(
    private val folder: File,
    private val verifyImage: (String, ByteArray) -> Unit = PackImage::verify,
) {
    private var cache: PackLibrary? = null

    @Synchronized
    fun open(): PackLibrary {
        cache?.let { return it }
        if (!folder.isDirectory && !folder.mkdirs()) throw PackError("无法打开资源包目录，请检查存储空间")
        val files = folder.listFiles() ?: throw PackError("无法读取资源包目录，请重试")
        // 进程若在外部选文件或预览中被终止，首次打开只回收本目录未提交的暂存件。
        files.filter { it.name.startsWith("import-") && it.extension == "part" }.forEach { it.delete() }
        val packs = files.filter { it.extension == "sypack" }.sortedByDescending { it.name }
            .map { PackArchive.read(it, verifyImage) }
        return PackLibrary(packs).also { cache = it }
    }

    fun preview(input: InputStream): PackReview {
        val current = open()
        val temp = File.createTempFile("import-", ".part", folder)
        try {
            temp.outputStream().use { out ->
                val buffer = ByteArray(64 * 1024)
                var size = 0L
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    size += n
                    if (size > PackArchive.MAX_BYTES) throw PackError("资源包不能超过 128 MiB，请拆分后导入")
                    out.write(buffer, 0, n)
                }
                out.fd.sync()
            }
            val pack = PackArchive.read(temp, verifyImage)
            current.checkNew(pack)
            return PackReview(pack)
        } catch (error: Throwable) {
            temp.delete()
            throw error
        }
    }

    @Synchronized
    fun install(review: PackReview): PackLibrary {
        val pack = review.pack
        require(pack.file.parentFile == folder && pack.file.extension == "part")
        val current = open()
        current.checkNew(pack)
        if (PackArchive.read(pack.file, verifyImage) != pack) throw PackError("预览后文件已变化，请重新导入")
        val target = File(folder, System.currentTimeMillis().toString() + "-" + UUID.randomUUID() + ".sypack")
        val next = PackLibrary(listOf(pack.copy(file = target)) + current.packs)
        Files.move(pack.file.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE)
        cache = next
        return next
    }
}
