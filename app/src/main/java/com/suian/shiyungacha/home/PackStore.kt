package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.io.Closeable
import java.io.File
import java.io.InputStream
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.UUID

/** 待确认的文件不会被 open() 发现。取消、离开页面或确认时释放，不记录外部 URI。 */
internal class PackReview internal constructor(val pack: ResourcePack, val base: PackLibrary) : Closeable {
    override fun close() { pack.file.delete() }
}

/**
 * 索引是唯一提交点。B 版只有 时间戳-UUID.sypack；新文件带 pack- 前缀，
 * 第一次导入中断且尚无索引时也绝不把它当作旧版安装。所有文件名都由应用分配。
 */
private class PackIndex(private val folder: File) {
    private val index = File(folder, "index.json")

    fun read(files: List<File>, load: (File) -> ResourcePack): PackLibrary {
        val archives = files.filter { it.extension == "sypack" }.associateBy { it.name }
        if (!index.exists()) {
            val old = archives.keys.filterNot { it.startsWith("pack-") }.sortedDescending()
            return PackLibrary(old.map { load(archives.getValue(it)) })
        }
        try {
            val data = JSONObject(index.readText())
            require(data.getInt("version") == 1)
            fun packs(key: String): List<ResourcePack> {
                val names = data.getJSONArray(key)
                return List(names.length()) { load(archives.getValue(names.getString(it))) }
            }
            return PackLibrary(packs("enabled"), packs("disabled"))
        } catch (e: PackError) {
            throw e
        } catch (_: Exception) {
            throw PackError("资源包索引或文件不完整，请检查本机存储后重试")
        }
    }

    fun save(next: PackLibrary) {
        val data = JSONObject()
            .put("version", 1)
            .put("enabled", JSONArray(next.packs.map { it.file.name }))
            .put("disabled", JSONArray(next.disabled.map { it.file.name }))
        val temp = File.createTempFile("index-", ".part", folder)
        try {
            temp.outputStream().use { out ->
                out.write(data.toString().encodeToByteArray())
                out.fd.sync()
            }
            Files.move(temp.toPath(), index.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
        } finally {
            temp.delete()
        }
    }
}

internal class PackStore(
    private val folder: File,
    private val verifyImage: (String, ByteArray) -> Unit = PackImage::verify,
) {
    private val index = PackIndex(folder)
    @Volatile private var cache: PackLibrary? = null

    /** 首页预读后取已发布视图，不等待后台正在校验的一批；库不可读时仍可开席。 */
    fun snapshot(): PackLibrary? = cache ?: try { open() } catch (_: java.io.IOException) { null }

    @Synchronized
    fun open(): PackLibrary {
        cache?.let { return it }
        if (!folder.isDirectory && !folder.mkdirs()) throw PackError("无法打开资源包目录，请检查存储空间")
        val files = folder.listFiles() ?: throw PackError("无法读取资源包目录，请重试")
        val loaded = index.read(files.toList()) { PackArchive.read(it, verifyImage) }
        // 卸载只撤销索引引用；旧餐仍可能按需读图。下次冷启动才回收无引用的私有副本。
        val live = loaded.installed.values.mapTo(hashSetOf()) { it.file }
        for (file in files) {
            val staged = file.extension == "part" && (file.name.startsWith("import-") || file.name.startsWith("index-"))
            if (staged || (file.extension == "sypack" && file !in live)) file.delete()
        }
        cache = loaded
        return loaded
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
            return PackReview(pack, current)
        } catch (error: Throwable) {
            temp.delete()
            throw error
        }
    }

    @Synchronized
    fun install(review: PackReview, position: Int? = 0): PackLibrary {
        val pack = review.pack
        require(pack.file.parentFile == folder && pack.file.extension == "part")
        checkCurrent(review.base)
        validate(pack)
        val target = File(folder, "pack-" + UUID.randomUUID() + ".sypack")
        val next = review.base.inserting(pack.copy(file = target), position)
        Files.move(pack.file.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE)
        try {
            return publish(next)
        } catch (failure: Throwable) {
            target.delete()
            throw failure
        }
    }

    @Synchronized
    fun apply(base: PackLibrary, order: PackOrder): PackLibrary {
        checkCurrent(base)
        val next = base.arranged(order)
        next.packs.forEach(::validate)
        return publish(next)
    }

    private fun checkCurrent(base: PackLibrary) {
        if (open() !== base) throw PackError("资源包列表已变化，请重新打开后再试")
    }

    private fun validate(pack: ResourcePack) {
        if (PackArchive.read(pack.file, verifyImage) != pack)
            throw PackError(pack.manifest.name + " 的文件已变化，请重新导入")
    }

    private fun publish(next: PackLibrary): PackLibrary {
        index.save(next)
        cache = next
        return next
    }
}
