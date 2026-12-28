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

/** 一次开席只建一个场景。午餐按连续摄影轨迹重投影；早晚餐按已解码的底片取景。 */
internal class FamilyStage(
    context: Context, val scene: FamilyScene, quality: Quality, val track: String?,
    failure: (Exception) -> Unit
) {
    val noon = if (scene == FamilyScene.NOON) NoonStage(context) else null
    private val sample = if (noon == null && quality == Quality.SAVER) 2 else 1
    private val film = if (noon == null) FilmStrip(context, scene, sample, failure) else null
    private val meter = RunMeter(context, System.currentTimeMillis(), quality, 540/sample,
        if (noon == null) 960/sample else 1200, scene.fps)
    private val samples = SceneSamples(scene)
    private var began: Long? = null
    private var firstMs: Long? = null

    fun start() {
        began = System.nanoTime()
        meter.start()
    }

    fun stop(reason: String) {
        if (began == null) return
        began = null
        meter.finishBackground(reason, firstMs, samples.frames(reason), scene.meal)
    }

    fun draw(c: Canvas, h: Float, elapsed: Float): FilmFrame? {
        if (elapsed >= 0f) stop("complete")
        if (elapsed >= 1670f) return null // 漆面已完全遮住空景
        val time = System.nanoTime()
        val target = scene.index(elapsed)
        noon?.draw(c, h, elapsed)
        val shot = film?.draw(c, h, target)
        began?.let { start ->
            if (samples.include(shot?.index ?: target, target)) {
                val end = System.nanoTime()
                if (firstMs == null) firstMs = (end - start) / 1_000_000
                meter.frame(time, true, end - time)
            }
        }
        return shot
    }

    fun release(reason: String) {
        stop(reason)
        film?.release()
    }
}

private class FilmStrip(
    context: Context, scene: FamilyScene, private val sample: Int, failure: (Exception) -> Unit
) {
    private val assets = context.assets
    private val folder = scene.folder
    private val camera: (Int) -> FilmFrame = assets.open("$folder/rail.bin").use { file ->
        val rail = file.readBytes()
        when (scene) {
            FamilyScene.SPARROW -> GustLens(rail)::at
            FamilyScene.FOLD -> assets.open("$folder/cover.bin").use { FoldLens(rail, it)::at }
            FamilyScene.NOON -> error("午餐按水乡摄影轨迹取景")
        }
    }
    private val worker = Executors.newSingleThreadExecutor { Thread(it, "Shiyun-$folder") }
    private val film = SceneStrip(scene.frames, worker, ::decode, failure)
    private val src = Rect()
    private val dest = RectF()
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)

    private fun decode(n: Int): Bitmap {
        val key = n.toString().padStart(3, '0')
        val options = BitmapFactory.Options().apply { inSampleSize = sample }
        return assets.open("$folder/frames/$key.jpg").use {
            checkNotNull(BitmapFactory.decodeStream(it, null, options)) { "$folder 空景 $n" }
        }
    }

    fun draw(c: Canvas, h: Float, target: Int): FilmFrame {
        val shot = film.request(target)
        val bmp = shot.value
        // 保持原始 9:16，窄长屏延展画幅外缘，不裁掉左下的回望。
        val top = (h - 640f) / 2f
        if (top > 0f) {
            bleed(c, bmp, top, h, true)
            bleed(c, bmp, top, h, false)
        }
        dest.set(0f,top,360f,top+640f)
        c.drawBitmap(bmp,null,dest,paint)
        return camera(shot.index)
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
        film.close()
        worker.shutdown()
    }
}
