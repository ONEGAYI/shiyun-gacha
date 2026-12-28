package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.RectF
import android.graphics.Shader
import java.util.concurrent.Executors

/** 空景、帘沿、首盘三者共用已解码的同一格。背景里没有食物。 */
internal class SparrowStage(context: Context, quality: Quality, failure: (Exception) -> Unit) {
    private val assets = context.assets
    private val rail = GustLens(assets.open("sparrow/rail.bin").use { it.readBytes() })
    private val worker = Executors.newSingleThreadExecutor { Thread(it, "Shiyun-sparrow") }
    private val sample = if (quality == Quality.SAVER) 2 else 1
    private val meter = RunMeter(context, System.currentTimeMillis(), quality, 540/sample, 960/sample, 30)
    private val samples = SparrowSamples()
    private var began: Long? = null
    private var firstMs: Long? = null
    private var film: SceneStrip<Bitmap>? = SceneStrip(worker, ::decode, failure)
    private val src = Rect()
    private val dest = RectF()
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)

    private fun decode(n: Int): Bitmap {
        val key = n.toString().padStart(3, '0')
        val options = BitmapFactory.Options().apply { inSampleSize = sample }
        return assets.open("sparrow/frames/$key.jpg").use {
            checkNotNull(BitmapFactory.decodeStream(it, null, options)) { "早雀空景 $n" }
        }
    }

    fun start() {
        began = System.nanoTime()
        meter.start()
    }

    fun stop(reason: String) {
        if (began == null) return
        began = null
        meter.finishBackground(reason, firstMs, samples.frames(reason))
    }

    fun draw(c: Canvas, h: Float, elapsed: Float): GustFrame {
        val time = System.nanoTime()
        val target = SparrowClock.index(elapsed)
        val shot = checkNotNull(film).request(target)
        val bmp = shot.value
        // 保持原始 9:16，窄长屏延展画幅外缘，不裁掉左下的回望。
        val top = (h - 640f) / 2f
        if (top > 0f) {
            bleed(c, bmp, top, h, true)
            bleed(c, bmp, top, h, false)
        }
        dest.set(0f,top,360f,top+640f)
        c.drawBitmap(bmp,null,dest,paint)
        began?.let { start ->
            if (samples.include(shot.index, target)) {
                val end = System.nanoTime()
                if (firstMs == null) firstMs = (end - start) / 1_000_000
                meter.frame(time, true, end - time)
            }
            if (elapsed >= 0f) stop("complete")
        }
        return rail.at(shot.index)
    }

    private fun bleed(c: Canvas, bmp: Bitmap, top: Float, h: Float, upper: Boolean) {
        val start = if (upper) top else h-top
        val end = if (upper) 0f else h
        val edge = if (upper) 0 else bmp.height-1
        src.set(0,edge,bmp.width,edge+1)
        dest.set(0f,minOf(start,end),360f,maxOf(start,end))
        c.drawBitmap(bmp,src,dest,paint)
        paint.shader = LinearGradient(0f,start,0f,end,Color.TRANSPARENT,0xd5131720.toInt(),Shader.TileMode.CLAMP)
        c.drawRect(dest,paint)
        paint.shader = null
    }

    fun release() {
        stop("cancel")
        film?.close()
        film = null
        worker.shutdown()
    }
}
