package com.suian.shiyungacha

import android.content.ContentResolver
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.net.Uri
import java.io.DataInputStream
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.nio.ByteBuffer
import java.nio.file.Files
import java.nio.file.StandardOpenOption
import java.util.UUID
import kotlin.math.roundToInt

/** 只保留缩小、纠正方向后重编码的签面，不留来源 URI、定位信息，也不覆盖旧桌用的照片。 */
internal object DishPhoto {
    private const val MAX_EDGE = 640
    private val photoName = Regex("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\\.jpg")
    fun folder(context: Context) = File(context.noBackupFilesDir, "dish-cards")

    fun resolve(folder: File, name: String?): File? =
        name?.takeIf(photoName::matches)?.let { File(folder, it) }

    fun size(width: Int, height: Int): Pair<Int, Int> {
        val scale = minOf(1.0, MAX_EDGE.toDouble() / maxOf(width, height))
        return maxOf(1, (width * scale).roundToInt()) to maxOf(1, (height * scale).roundToInt())
    }

    fun read(context: Context, name: String?): Bitmap? {
        if (name == null) return null
        val file = resolve(folder(context), name) ?: return null
        return if (file.isFile) BitmapFactory.decodeFile(file.path) else null
    }

    fun copyFrom(context: Context, uri: Uri): String {
        require(uri.scheme == ContentResolver.SCHEME_CONTENT)
        val source = ImageDecoder.createSource(context.contentResolver, uri)
        return writeNew(folder(context)) { output ->
            val image = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
                val (w, h) = size(info.size.width, info.size.height)
                decoder.setTargetSize(w, h)
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            }
            save(image, output)
        }.name
    }

    /** 导出只读取本机已处理过的签面，不重新访问原图。 */
    fun forExport(folder: File, name: String): ByteArray {
        val file = resolve(folder, name)?.takeIf { it.isFile }
            ?: throw MenuFileError("找不到照片，请重新选图或改用菜名签")
        val bytes = file.inputStream().use { input ->
            val length = input.channel.size()
            if (length > MenuArchive.MAX_PHOTO_BYTES) throw MenuFileError("照片过大，请重新选图")
            ByteArray(length.toInt()).also { DataInputStream(input).readFully(it) }
        }
        verify(bytes)
        return bytes
    }

    fun verify(bytes: ByteArray) = decode(bytes).recycle()

    fun reencode(bytes: ByteArray, output: OutputStream) = save(decode(bytes), output)

    /** 先限制附件和图像头声明的尺寸，再分配像素；不允许解码器容错补齐截断的 JPEG。 */
    private fun decode(bytes: ByteArray): Bitmap {
        val error = "照片签面损坏或尺寸不符，请重新选图后导出"
        if (bytes.size !in 4..MenuArchive.MAX_PHOTO_BYTES ||
            bytes[0] != 0xff.toByte() || bytes[1] != 0xd8.toByte() ||
            bytes[bytes.lastIndex - 1] != 0xff.toByte() || bytes.last() != 0xd9.toByte()
        ) throw MenuFileError(error)
        try {
            return ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(bytes))) { decoder, info, _ ->
                if (info.mimeType != "image/jpeg" || info.size.width !in 1..MAX_EDGE ||
                    info.size.height !in 1..MAX_EDGE) throw MenuFileError(error)
                decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
            }
        } catch (_: IOException) {
            throw MenuFileError(error)
        }
    }

    private fun save(image: Bitmap, output: OutputStream) {
        try {
            if (!image.compress(Bitmap.CompressFormat.JPEG, 90, output)) throw IOException("保存照片失败")
        } finally {
            image.recycle()
        }
    }

    fun writeNew(folder: File, encode: (OutputStream) -> Unit): File {
        folder.mkdirs()
        val file = File(folder, "${UUID.randomUUID()}.jpg")
        val output = Files.newOutputStream(file.toPath(), StandardOpenOption.CREATE_NEW)
        try {
            output.buffered().use(encode)
            return file
        } catch (failure: Throwable) {
            file.delete()
            throw failure
        }
    }
}
