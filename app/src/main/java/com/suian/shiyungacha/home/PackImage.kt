package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageDecoder
import kotlinx.coroutines.Dispatchers
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 上桌着色器只读 RGB，菜单也按同一原色取样。题字和图片签则要交给 Canvas 合成。 */
internal class PackBitmapDecoder<T>(private val read: (ByteArray, Int, Boolean) -> T?) {
    fun model(data: ByteArray, edge: Int) = read(data, edge, false)
    fun canvas(data: ByteArray, edge: Int) = read(data, edge, true)
}

/** 校验时不接受部分解码。展示时只读取已验证的私有附件，不访问下载文件。 */
internal object PackImage {
    private const val MAX_EDGE = 2048
    // 快速滚动时，尚未开始的旧行跟着组合取消，避免同时解压多盘或占满 IO 工作线程。
    val previewWorker = Dispatchers.IO.limitedParallelism(1)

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

    private val decoder = PackBitmapDecoder(::read)
    fun decode(data: ByteArray, edge: Int) = decoder.canvas(data, edge)
    fun decodeModel(data: ByteArray, edge: Int) = decoder.model(data, edge)

    private fun read(data: ByteArray, edge: Int, premultiplied: Boolean): Bitmap? {
        val opts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, opts)
        opts.inJustDecodeBounds = false
        opts.inPremultiplied = premultiplied
        opts.inSampleSize = 1
        while (maxOf(opts.outWidth, opts.outHeight) > edge * opts.inSampleSize) opts.inSampleSize *= 2
        return BitmapFactory.decodeByteArray(data, 0, data.size, opts)
    }

    private fun texture(data: ByteArray): TrayPixels? {
        val image = decodeModel(data, 512) ?: return null
        return try {
            val pixels = IntArray(image.width * image.height)
            image.getPixels(pixels, 0, image.width, 0, 0, image.width, image.height)
            TrayPixels(image.width, image.height, pixels)
        } finally {
            image.recycle()
        }
    }

    /** 有模型时只拍当前盘子，不能让目录旧照或 preview.webp 抢先。 */
    fun preview(library: PackLibrary?, foodId: String?, edge: Int): Bitmap? {
        if (library == null || foodId == null) return null
        try {
            library.modelPreview(foodId, ::texture)?.let {
                return Bitmap.createBitmap(it.argb, it.width, it.height, Bitmap.Config.ARGB_8888)
            }
        } catch (_: IOException) {
            // 预览中的暂存文件可能刚被撤销；不缓存失败。
        }
        return picture(library, foodId, edge)
    }

    /** 无模型的图片签直接解码原附件；不可读时仍按原快照上字牌。 */
    fun picture(library: PackLibrary?, foodId: String, edge: Int): Bitmap? {
        return try {
            library?.preview(foodId)?.let { decode(it, edge) }
        } catch (_: IOException) {
            null
        }
    }
}
