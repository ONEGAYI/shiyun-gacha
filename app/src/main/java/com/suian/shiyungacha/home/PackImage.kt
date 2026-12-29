package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 校验时不接受部分解码。展示时只读取已验证的私有附件，不访问下载文件。 */
internal object PackImage {
    private const val MAX_EDGE = 2048

    fun verify(path: String, data: ByteArray) {
        val webp = path.endsWith(".webp")
        val type = if (webp) "image/webp" else "image/png"
        val error = "请使用完整的 $type 静态图片，边长不超过 $MAX_EDGE"
        if (webp && (data.size < 12 || ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
                .getInt(4) != data.size - 8)) throw PackError(error)
        ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(data))) { decoder, info, _ ->
            if (info.mimeType != type || info.isAnimated || info.size.width !in 1..MAX_EDGE ||
                info.size.height !in 1..MAX_EDGE) throw PackError(error)
            decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        }.recycle()
    }

    fun decode(data: ByteArray, edge: Int): Bitmap? {
        val opts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, opts)
        opts.inJustDecodeBounds = false
        opts.inSampleSize = 1
        while (maxOf(opts.outWidth, opts.outHeight) > edge * opts.inSampleSize) opts.inSampleSize *= 2
        return BitmapFactory.decodeByteArray(data, 0, data.size, opts)
    }

    /** 已装签面不可读时，仍按原快照上字牌。 */
    fun preview(library: PackLibrary?, foodId: String?, edge: Int): Bitmap? {
        if (library == null || foodId == null) return null
        return try {
            library.preview(foodId)?.let { decode(it, edge) }
        } catch (_: IOException) {
            null
        }
    }
}
