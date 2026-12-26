package com.suian.shiyungacha

import android.annotation.TargetApi
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.PixelFormat
import android.graphics.Rect
import android.graphics.RenderNode
import android.graphics.drawable.Drawable
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.util.Log
import android.view.PixelCopy
import android.view.TextureView
import android.view.ViewTreeObserver
import android.view.Window
import java.io.File
import java.io.IOException
import kotlin.math.roundToInt

/** 仅调试取证；主线程每轮一实例，传本 Activity 的窗口、全幅片面和私有缓存目录。 */
internal class FrameWitness(
    private val window: Window, private val view: TextureView, private val directory: File,
) {
    private var session: WindowRun? = null

    fun start(run: Int) {
        if (Build.VERSION.SDK_INT < 29 || !view.isAttachedToWindow ||
            !view.isHardwareAccelerated || view.rootView !== window.decorView || session != null) return
        session = WindowRun(window, view, File(directory, "witness-$run.csv"))
    }

    fun stop() {
        if (Build.VERSION.SDK_INT >= 29) session?.stop()
        session = null
    }
}

/** 不驱动 UI 刷新。仅在已有 preDraw 中重录被 decor 引用的小节点，不 invalidate。 */
@TargetApi(29)
private class WindowRun(
    private val window: Window, private val view: TextureView, private val output: File,
) : Drawable(), ViewTreeObserver.OnPreDrawListener {
    private val decor = window.decorView
    private val tree = decor.viewTreeObserver
    private val node = RenderNode("window-witness")
    private val white = Paint(0).apply { color = Color.WHITE }
    private val log = WitnessLog()
    private val worker = HandlerThread("window-readback").apply { start() }
    private val queue = Handler(worker.looper)
    private val bitmap = Bitmap.createBitmap(96, 16, Bitmap.Config.ARGB_8888)
    private val pixels = IntArray(96 * 16)
    private val location = IntArray(2)
    @Volatile private var active = true
    @Volatile private var busy = false
    private var ending = false // 仅回读线程

    init {
        setBounds(0, 0, decor.width, decor.height)
        decor.overlay.add(this)
        tree.addOnPreDrawListener(this)
    }

    override fun onPreDraw(): Boolean {
        if (!active || view.width <= 0 || view.height <= 0) return true
        // 重播前可能缩小片面展示控制条；在本次布局结束后才取位置。
        view.getLocationInWindow(location)
        val (l, t, r, b) = WitnessStrip(view.width, view.height, location[0], location[1]).box()
        if (l < 0 || t < 0 || r > decor.width || b > decor.height || r <= l || b-t < 2) return true
        val id = log.mark(System.nanoTime())
        if (id < 0) return true
        val bits = WitnessCode.uiBits(id)
        node.setPosition(l, (t+b)/2, r, b)
        val canvas = node.beginRecording()
        try {
            canvas.drawColor(Color.BLACK)
            val step = node.width / 24f
            for (i in 0 until 24) if (bits and (1 shl i) != 0) {
                canvas.drawRect(i*step, 0f, (i+1)*step, node.height.toFloat(), white)
            }
        } finally {
            node.endRecording()
        }
        // 只有提交才触发；繁忙时丢弃请求，不排队追旧帧。提交回调不等于读到的帧。
        tree.registerFrameCommitCallback {
            if (active && !busy) {
                busy = true
                queue.post { copy(Rect(l, t, r, b)) }
            }
        }
        return true
    }

    override fun draw(canvas: Canvas) {
        if (canvas.isHardwareAccelerated) canvas.drawRenderNode(node)
    }
    override fun setAlpha(alpha: Int) = Unit
    override fun setColorFilter(colorFilter: ColorFilter?) = Unit
    @Deprecated("Drawable API")
    override fun getOpacity() = PixelFormat.TRANSLUCENT

    private fun copy(strip: Rect) {
        val request = System.nanoTime()
        try {
            PixelCopy.request(window, strip, bitmap, { status ->
                val done = System.nanoTime()
                if (status == PixelCopy.SUCCESS) {
                    bitmap.getPixels(pixels, 0, 96, 0, 0, 96, 16)
                    log.record(request, done, status, WitnessCode.frame(pixels), WitnessCode.ui(pixels))
                } else {
                    log.record(request, done, status, -1, -1)
                }
                complete()
            }, queue)
        } catch (_: IllegalArgumentException) {
            // 暂停或退出时窗口 Surface 可能已经消失。不能复用上次位图冒充本次结果。
            log.record(request, System.nanoTime(), -1, -1, -1)
            complete()
        }
    }

    fun stop() {
        active = false
        if (tree.isAlive) tree.removeOnPreDrawListener(this)
        decor.overlay.remove(this)
        queue.post {
            ending = true
            if (!busy) export()
        }
    }

    private fun complete() {
        busy = false
        if (ending) export()
    }

    private fun export() {
        bitmap.recycle()
        try {
            val tmp = File(output.parentFile, output.name + ".tmp")
            tmp.writeText(log.csv())
            if (!tmp.renameTo(output)) throw IOException("rename failed")
        } catch (error: IOException) {
            Log.e("FrameWitness", "无法保存 ${output.name}", error)
        } finally {
            worker.quitSafely()
        }
    }
}

/** UI 写时标，回读线程写样本；停止后才按实际读出的序号关联。 */
internal class WitnessLog {
    private val times = LongArray(2048)
    private var last = 0
    private data class Sample(val start: Long, val end: Long, val status: Int, val frame: Int, val ui: Int)
    private val samples = ArrayList<Sample>(1024)

    fun mark(ns: Long): Int {
        if (last == times.lastIndex) return -1
        times[++last] = ns
        return last
    }

    fun record(start: Long, end: Long, status: Int, frame: Int, ui: Int) {
        samples.add(Sample(start, end, status, frame, ui))
    }

    fun csv() = buildString {
        appendLine("requestNs,doneNs,status,frame,ui,preDrawNs")
        for ((start, end, status, frame, ui) in samples) {
            val stamp = if (ui in 1..last) times[ui] else 0L
            appendLine("$start,$end,$status,$frame,$ui,$stamp")
        }
    }
}

/** 片内 720×1600 左上原点；坐标相对 TextureView，转为窗口中的半开区间。 */
internal class WitnessStrip(
    private val width: Int, private val height: Int, private val x: Int, private val y: Int,
) {
    private fun px(n: Int) = x + (n * width / 720f).roundToInt()
    private fun py(n: Int) = y + (n * height / 1600f).roundToInt()
    fun box() = listOf(px(24), py(12), px(120), py(28))
}

/** PixelCopy 缩回 96×16。每格宽 4，高 8；从左到右为低位到高位。 */
internal object WitnessCode {
    // 源标 0101 + 10 位 f + 10 位反码；窗口标 10 + 11 位序号 + 11 位反码。
    fun uiBits(id: Int) = 1 or (id shl 2) or ((id xor 2047) shl 13)
    fun frame(pixels: IntArray) = decode(pixels, 0, 10, 0b1010).takeIf { it in 0..683 } ?: -1
    fun ui(pixels: IntArray) = decode(pixels, 8, 11, 0b01).takeIf { it > 0 } ?: -1

    // 只读格心的 2×2，不做多数投票；遇到灰阶、彩色或同格不一致直接放弃这行。
    private fun decode(pixels: IntArray, top: Int, count: Int, prefix: Int): Int {
        var bits = 0
        for (i in 0 until 24) {
            var cell = -1
            for (y in top+3..top+4) for (x in 4*i+1..4*i+2) {
                val p = pixels[96*y+x]
                val r = p ushr 16 and 255
                val g = p ushr 8 and 255
                val b = p and 255
                val bit = when {
                    maxOf(r, g, b) <= 70 -> 0
                    minOf(r, g, b) >= 170 -> 1
                    else -> return -1
                }
                if (cell >= 0 && cell != bit) return -1
                cell = bit
            }
            bits = bits or (cell shl i)
        }
        val shift = 24 - 2*count
        if (bits and ((1 shl shift) - 1) != prefix) return -1
        val mask = (1 shl count) - 1
        val id = bits ushr shift and mask
        return if (bits ushr (shift + count) == (id xor mask)) id else -1
    }
}
