package com.suian.shiyungacha

import java.io.File
import java.io.InputStream
import java.io.OutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.security.MessageDigest
import java.util.concurrent.CancellationException
import java.util.zip.ZipFile
import java.util.zip.ZipInputStream

internal const val MARKET_ZIP_LIMIT = 512 * 1024 * 1024L

/** 离线导入核对整份目录，按需安装时仍逐菜核对将要提交的那份副本。 */
internal fun InputStream.copyVerified(size: Long, expected: String, out: OutputStream? = null) {
    val digest = MessageDigest.getInstance("SHA-256")
    if (copyMarket(out, size, digest) != size || digest.digest().marketHex() != expected) {
        throw PackError("餐品文件与餐品目录不符，请重新下载")
    }
}

/** 文件选择器只提供流。先保存有界的原始 ZIP，不以来源给出的路径在手机上创建文件。 */
internal object MarketDownload {
    private const val MAX_ENTRIES = MARKET_DISHES * 2 + 1
    private const val BAD_ZIP = "离线目录 ZIP 不完整或已损坏，请重新导入"

    // 开 ZipFile 前核对单卷 ZIP32 目录开销；导入时额外核对中央目录和本地头的对应关系。
    private fun count(file: File, importing: Boolean): Int {
        val length = file.length()
        require(length in 22..MARKET_ZIP_LIMIT)
        val end = ByteBuffer.allocate(22).order(ByteOrder.LITTLE_ENDIAN)
        RandomAccessFile(file, "r").use {
            it.seek(length - 22)
            it.readFully(end.array())
        }
        require(end.int == 0x06054b50 && end.int == 0)
        val count = end.short.toInt()
        require(count in 3..MAX_ENTRIES && end.short.toInt() == count)
        val size = end.int
        val start = end.int.toLong()
        require(size in 1..count * 1024 && start >= 0 && start + size + 22 == length && end.short.toInt() == 0)
        if (importing) PackArchive.checkOffsets(file, start, size, count) {
            if (Thread.currentThread().isInterrupted) throw CancellationException()
        }
        return count
    }

    fun inspect(file: File): Pair<MarketSource, ByteArray> = marketRead(BAD_ZIP) {
        val count = count(file, importing = true)
        ZipFile(file).use { zip ->
            require(zip.size() == count)
            val remaining = zip.entries().asSequence().associateByTo(mutableMapOf()) { it.name }
            require(remaining.size == count && remaining.values.sumOf { it.size } <= MARKET_ZIP_LIMIT)
            val root = remaining.getValue(MARKET_INDEX)
            require(root.size in 1..MARKET_INDEX_LIMIT)
            val indexBytes = zip.getInputStream(root).use { it.marketBytes(root.size) }
            val source = readMarketIndex(indexBytes, endpoint = "", offline = true)
            require(count == source.foods.size * 2 + 1)
            val hashes = mutableMapOf<String, String>()
            for (item in source.foods) {
                val dish = item.url.substringAfterLast('/')
                val thumb = item.preview.substringAfterLast('/')
                require(remaining.getValue(dish).size == item.bytes)
                require(remaining.getValue(thumb).size in 1..MARKET_THUMB_LIMIT)
                hashes[dish] = item.sha256
                hashes[thumb] = item.previewSha256
            }

            // ZipFile 支持任意顺序取餐品目录；顺序读再逐项核 CRC、实际大小和目录摘要。
            ZipInputStream(file.inputStream().buffered()).use { stream ->
                while (true) {
                    val local = stream.nextEntry ?: break
                    val entry = requireNotNull(remaining.remove(local.name))
                    if (local.name == MARKET_INDEX) require(stream.marketBytes(entry.size).contentEquals(indexBytes))
                    else stream.copyVerified(entry.size, hashes.getValue(local.name))
                    require(local.size == entry.size && local.crc == entry.crc &&
                        local.method == entry.method && local.compressedSize == entry.compressedSize)
                }
            }
            require(remaining.isEmpty())
            source to indexBytes
        }
    }

    fun <T> read(file: File, path: String, action: (InputStream) -> T): T = marketRead(BAD_ZIP) {
        count(file, importing = false)
        ZipFile(file).use { zip ->
            val entry = zip.getEntry(path.substringAfterLast('/')) ?: throw PackError(BAD_ZIP)
            zip.getInputStream(entry).use(action)
        }
    }
}
