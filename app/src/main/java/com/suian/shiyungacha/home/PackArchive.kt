package com.suian.shiyungacha

import com.suian.shiyungacha.PackSchema.SEG
import java.io.DataInputStream
import java.io.File
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.CancellationException
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipInputStream

/** 路径是包内索引，绝不作为手机文件名使用。 */
internal data class ResourcePack(
    val file: File,
    val manifest: PackManifest,
    private val files: Map<String, Pair<Long, Long>>, // 解压长度与 ZIP CRC，确认时不得换掉预览的签面
    val foods: Map<String, PackFood>,
    val modelSlots: Map<String, List<TraySlot>> = emptyMap(),
    val labelFiles: Map<String, PackLabelFile> = emptyMap(),
) {
    val paths get() = files.keys

    fun entryInfo(path: String) = files.getValue(path)

    fun sameFile(path: String, other: ResourcePack) = files.getValue(path) == other.files.getValue(path)

    fun bytes(path: String): ByteArray {
        val (size, crc) = files.getValue(path)
        return ZipFile(file).use { zip ->
            val entry = zip.getEntry(path) ?: throw PackError("找不到 $path")
            val data = ByteArray(size.toInt())
            DataInputStream(zip.getInputStream(entry)).use {
                it.readFully(data)
                if (it.read() != -1 || CRC32().apply { update(data) }.value != crc)
                    throw PackError("$path 读取失败，请检查资源包")
            }
            data
        }
    }
}

internal object PackArchive {
    const val MAX_BYTES = 128 * 1024 * 1024
    private const val MANIFEST = "manifest.json"
    private const val LABEL_KIND = "facet|tag|bindings"
    private val directory = Regex("assets/(?:$SEG/(?:(?:$LABEL_KIND)/|food/(?:$SEG/(?:textures/)?)?)?)?")
    private val labelFile = Regex("""assets/($SEG)/($LABEL_KIND)/($SEG)\.json""")
    private val food = Regex("""assets/($SEG)/food/($SEG)/food\.json""")
    private val model = Regex("""assets/$SEG/food/$SEG/model\.tray""")
    private val image = Regex("""assets/$SEG/food/$SEG/(?:preview\.webp|lettering\.png|textures/$SEG\.png)""")
    private const val BAD_ZIP = "ZIP 目录或数据损坏，请用打包工具重新生成 .sypack"

    private fun limit(path: String) = when {
        directory.matches(path) -> 0
        path == MANIFEST || food.matches(path) || labelFile.matches(path) -> 64
        path == "LICENSE" -> 256
        model.matches(path) -> 9 * 1024
        path == "icon.png" || image.matches(path) -> 4096
        path == "menu.json" -> throw PackError("menu.json 是菜单文件，请从菜单管理导入")
        else -> throw PackError("不支持的路径，请检查目录层级和小写 ID")
    }

    // 顺序解压不使用目录里的偏移，但上桌时按路径随机读取会用。逐项核对所指本地头的文件名。
    internal fun checkOffsets(file: File, start: Long, size: Int, count: Int, checkActive: () -> Unit) {
        val central = ByteBuffer.allocate(size).order(ByteOrder.LITTLE_ENDIAN)
        val local = ByteBuffer.allocate(30).order(ByteOrder.LITTLE_ENDIAN)
        RandomAccessFile(file, "r").use { input ->
            input.seek(start)
            input.readFully(central.array())
            repeat(count) {
                checkActive()
                val pos = central.position()
                require(central.getInt(pos) == 0x02014b50)
                fun length(offset: Int) = central.getShort(pos + offset).toInt() and 0xffff
                val name = length(28)
                val offset = central.getInt(pos + 42).toLong()
                require(name in 1..256 && offset in 0 until start)
                if (central.getInt(pos + 38) ushr 28 == 10) throw PackError("请移除 ZIP 中的符号链接")
                input.seek(offset)
                input.readFully(local.array())
                require(local.getInt(0) == 0x04034b50 && local.getShort(26).toInt() == name)
                val headerName = ByteArray(name)
                input.readFully(headerName)
                require(headerName.indices.all { headerName[it] == central.get(pos + 46 + it) })
                central.position(pos + 46 + name + length(30) + length(32))
            }
            require(!central.hasRemaining())
        }
    }

    // 先约束目录体积再交给 ZipFile；仅单卷 ZIP32，无归档注释。
    private fun entries(file: File, checkActive: () -> Unit): MutableMap<String, ZipEntry> {
        val length = file.length()
        if (length > MAX_BYTES) throw PackError("资源包不能超过 128 MiB，请拆分后导入")
        if (length < 22) throw PackError(BAD_ZIP)
        val end = ByteBuffer.allocate(22).order(ByteOrder.LITTLE_ENDIAN)
        RandomAccessFile(file, "r").use {
            it.seek(length - 22)
            it.readFully(end.array())
        }
        require(end.int == 0x06054b50 && end.int == 0)
        val count = end.short.toInt()
        if (count !in 1..1024) throw PackError("请检查 ZIP 目录，最多 1024 项")
        require(count == end.short.toInt())
        val size = end.int
        val start = end.int.toLong()
        require(size in 1..count * 1024 && start + size + 22 == length && end.short.toInt() == 0)
        checkOffsets(file, start, size, count, checkActive)
        checkActive()
        return ZipFile(file).use { zip ->
            val entries = zip.entries().asSequence().associateByTo(linkedMapOf()) {
                checkActive()
                it.name
            }
            if (entries.size != count || zip.size() != count) throw PackError("ZIP 目录有重复路径或数量不符")
            if (MANIFEST !in entries) throw PackError("根目录缺少 manifest.json，请选资源包而不是菜单")
            entries
        }
    }

    fun read(file: File, verifyImage: (String, ByteArray) -> Unit = PackImage::verify): ResourcePack =
        read(file, verifyImage) {}

    /** 对照本地头、中央目录和实际解压长度，逐项验 CRC，只持有当前文件的字节。 */
    fun read(file: File, verifyImage: (String, ByteArray) -> Unit, checkActive: () -> Unit): ResourcePack {
        var path = "ZIP"
        try {
            checkActive()
            val remaining = entries(file, checkActive)
            val files = remaining.filterValues { !it.isDirectory }.mapValues { it.value.size to it.value.crc }
            val foods = linkedMapOf<String, PackFood>()
            val labels = linkedMapOf<String, PackLabelFile>()
            val slots = linkedMapOf<String, List<TraySlot>>()
            var manifest: PackManifest? = null
            var total = 0L
            var jsonBytes = 0L
            ZipInputStream(file.inputStream().buffered()).use { zip ->
                val stream = DataInputStream(zip)
                while (true) {
                    checkActive()
                    val local = zip.nextEntry ?: break
                    path = local.name
                    val entry = remaining.remove(path) ?: throw PackError("重复路径或目录不符，请重新打包")
                    val maxKiB = limit(path)
                    if (maxKiB == 0) require(entry.size == 0L)
                    else if (entry.size !in 1..maxKiB * 1024L) throw PackError("文件应非空且不超过 $maxKiB KiB")
                    total += entry.size
                    if (total > MAX_BYTES) throw PackError("解压后超过 128 MiB，请拆分资源包")
                    val data = ByteArray(entry.size.toInt())
                    val chunk = 64 * 1024
                    for (offset in data.indices step chunk) {
                        checkActive()
                        stream.readFully(data, offset, minOf(chunk, data.size - offset))
                    }
                    checkActive()
                    require(stream.read() == -1 && local.size == entry.size && local.crc == entry.crc &&
                        local.compressedSize == entry.compressedSize && local.method == entry.method)
                    when {
                        entry.isDirectory -> continue
                        path == "LICENSE" -> data.decodeToString(throwOnInvalidSequence = true)
                        path.endsWith(".tray") -> {
                            val mesh = TrayGLMesh.read(data)
                            checkActive()
                            mesh.verifyGeometry()
                            if (mesh.textureOffset < data.size) {
                                // 解码器可能读到最后一行像素就成功；另核对 PNG 签名与完整的空 IEND 块。
                                val png = ByteBuffer.wrap(data)
                                if (data.size - mesh.textureOffset < 20 ||
                                    png.getLong(mesh.textureOffset) != 0x89504e470d0a1a0aUL.toLong() ||
                                    png.getInt(data.size - 12) != 0 || png.getLong(data.size - 8) != 0x49454e44ae426082L)
                                    throw PackError("内嵌 PNG 不完整，请重新导出")
                                checkActive()
                                verifyImage("$path/atlas.png", data.copyOfRange(mesh.textureOffset, data.size))
                            }
                            slots[path] = mesh.slots
                        }
                        path.endsWith(".json") -> {
                            jsonBytes += entry.size
                            if (jsonBytes > 4 * 1024 * 1024) throw PackError("JSON 合计超过 4 MiB，请拆分资源包")
                            val json = ArchiveJson(data, 128, 512).read()
                            if (path == MANIFEST) manifest = PackSchema.manifest(json, files.keys)
                            else if (food.matches(path)) {
                                val (scope, key) = food.matchEntire(path)!!.destructured
                                val id = "$scope:food/$key"
                                foods[id] = PackSchema.food(id, json)
                            } else {
                                val (scope, kind, key) = labelFile.matchEntire(path)!!.destructured
                                labels[path] = PackSchema.labelFile(scope, kind, key, json)
                            }
                        }
                        else -> verifyImage(path, data)
                    }
                }
            }
            require(remaining.isEmpty())
            return ResourcePack(file, manifest!!, files, foods, slots, labels)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            val reason = (e as? PackError)?.message ?: when {
                path.endsWith(".json") -> "文件损坏或 JSON 有误，请检查 UTF-8、重复字段后重新打包"
                path.endsWith(".tray") -> (if (e is IllegalArgumentException) e.message else null)
                    ?.plus("，请重新编译模型") ?: "模型或内嵌图集损坏，请重新编译"
                path.endsWith(".webp") || path.endsWith(".png") -> "图片损坏或格式不符，请重新导出"
                else -> BAD_ZIP
            }
            throw PackError(path.take(240) + "：" + reason)
        }
    }
}
