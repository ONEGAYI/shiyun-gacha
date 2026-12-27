package com.suian.shiyungacha

import android.content.ContentResolver
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import android.net.Uri
import java.io.File
import java.io.IOException
import java.util.UUID
import kotlin.math.roundToInt

/** 只保留缩小、纠正方向后重编码的签面，不留来源 URI、定位信息，也不覆盖旧桌用的照片。 */
internal object DishPhoto {
    private val photoName = Regex("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\\.jpg")
    private fun folder(context: Context) = File(context.noBackupFilesDir, "dish-cards")

    fun resolve(folder: File, name: String?): File? =
        name?.takeIf(photoName::matches)?.let { File(folder, it) }

    fun size(width: Int, height: Int): Pair<Int, Int> {
        val scale = minOf(1.0, 640.0 / maxOf(width, height))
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
        val image = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
            val (w, h) = size(info.size.width, info.size.height)
            decoder.setTargetSize(w, h)
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        }
        val file = File(folder(context), "${UUID.randomUUID()}.jpg")
        try {
            file.parentFile?.mkdirs()
            file.outputStream().use {
                if (!image.compress(Bitmap.CompressFormat.JPEG, 90, it)) throw IOException("保存照片失败")
            }
            return file.name
        } catch (e: IOException) {
            file.delete()
            throw e
        } finally {
            image.recycle()
        }
    }
}
