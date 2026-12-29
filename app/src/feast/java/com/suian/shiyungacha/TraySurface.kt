package com.suian.shiyungacha

import android.content.Context
import android.graphics.PixelFormat
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Log
import android.view.MotionEvent
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.ViewTreeObserver
import java.util.concurrent.CountDownLatch

/** 食签墙的透明食器层。UI 只投递快照，不等解码、绘制或交换缓冲。 */
internal class TraySurface(context: Context, private val library: PackLibrary?, private val fail: (String) -> Unit) :
    SurfaceView(context), SurfaceHolder.Callback2 {
    private val thread = HandlerThread("Shiyun-trays").apply { start() }
    private val queue = Handler(thread.looper)
    private val ui = Handler(Looper.getMainLooper())
    private val frames = TrayGLFrames()
    private val curtain = CurtainGate(::publish)
    private val beforeDraw = ViewTreeObserver.OnPreDrawListener {
        if (curtain.watching && Build.VERSION.SDK_INT >= 29 && isHardwareAccelerated) {
            viewTreeObserver.registerFrameCommitCallback(curtain.beforeDraw())
        }
        true
    }
    @Volatile private var target: Surface? = null
    @Volatile private var closed = false

    // 以下状态只在绘制线程读写。
    private val waiting = linkedSetOf<String>()
    private var window: TrayGLWindow? = null
    private var renderer: TrayGLRenderer? = null
    private var presented: TrayGLFrame? = null
    private var pixelsX = 0
    private var pixelsY = 0

    init {
        setZOrderOnTop(true)
        holder.setFormat(PixelFormat.RGBA_8888)
        holder.addCallback(this)
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    override fun onTouchEvent(event: MotionEvent) = false

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        viewTreeObserver.addOnPreDrawListener(beforeDraw)
    }

    override fun onDetachedFromWindow() {
        viewTreeObserver.removeOnPreDrawListener(beforeDraw)
        super.onDetachedFromWindow()
    }

    fun submit(
        items: List<TrayItem>, viewHeight: Float, clipTop: Float, clipBottom: Float,
        film: FilmFrame? = null
    ) {
        if (closed) return
        // 全遮时空层照常清一次，不跟随摄影表重复唤醒。
        val shot = if (items.isEmpty()) null else film
        val ready = curtain.submit(TrayGLFrame(items, viewHeight, clipTop, clipBottom, shot)) ?: return
        if (Build.VERSION.SDK_INT >= 29 && isHardwareAccelerated) {
            viewTreeObserver.registerFrameCommitCallback(ready)
        } else {
            // Android 9 或软件绘制没有窗口提交回调，至少等本次绘制遍历结束。
            postOnAnimation(ready)
        }
    }

    private fun publish(frame: TrayGLFrame) {
        if (!closed && frames.offer(frame)) {
            queue.post { render(frames.take()) }
        }
    }

    fun prepare(keys: List<String>) {
        if (closed) return
        val snapshot = keys.distinct()
        queue.post {
            waiting.addAll(snapshot)
            scheduleWarmup()
        }
    }

    // 一次只预热一盘，下一盘排到可见帧和窗口事件之后。
    private val warm = Runnable {
        val output = window ?: return@Runnable
        guard(output.surface) {
            val r = checkNotNull(renderer)
            val pending = waiting.iterator()
            while (pending.hasNext()) {
                val key = pending.next()
                pending.remove()
                if (!r.loaded(key)) {
                    r.prepare(key)
                    break
                }
            }
            scheduleWarmup()
        }
    }

    private fun scheduleWarmup() {
        if (waiting.isNotEmpty() && window != null) {
            queue.removeCallbacks(warm)
            queue.post(warm)
        }
    }

    private fun render(frame: TrayGLFrame) {
        val output = window ?: return
        if (frame === presented || pixelsX <= 0 || pixelsY <= 0) return
        guard(output.surface) {
            val r = checkNotNull(renderer)
            for (i in frame.items.indices) {
                val item = frame.items[i]
                if (item.pose.opacity > 0f && item.pose.width > 0f && !r.loaded(item.key)) {
                    r.prepare(item.key)
                    // 首次解码时可能已经跳过、换菜或旋转；不再提交旧快照。
                    if (frames.latest !== frame || target !== output.surface) return
                }
            }
            r.draw(frame, pixelsX, pixelsY)
            if (target === output.surface && frames.mayPresent(frame)) {
                output.swap(frame.items.isNotEmpty())
                presented = frame
            }
        }
    }

    private inline fun guard(surface: Surface, action: () -> Unit) {
        if (target !== surface) return
        try {
            action()
        } catch (e: Exception) {
            disconnect()
            Log.e("TraySurface", "食器层绘制失败", e)
            ui.post { if (target === surface) fail(e.message ?: "食器层绘制失败") }
        }
    }

    override fun surfaceCreated(holder: SurfaceHolder) {
        if (closed) return
        val surface = holder.surface
        target = surface
        queue.post {
            guard(surface) {
                val output = TrayGLWindow(surface)
                window = output
                output.open()
                renderer = TrayGLRenderer(context.applicationContext, library)
            }
        }
    }

    override fun surfaceChanged(holder: SurfaceHolder, format: Int, w: Int, h: Int) {
        val surface = holder.surface
        queue.post {
            if (window?.surface !== surface) return@post
            pixelsX = w
            pixelsY = h
        }
    }

    override fun surfaceRedrawNeeded(holder: SurfaceHolder) = surfaceRedrawNeededAsync(holder, Runnable {})

    override fun surfaceRedrawNeededAsync(holder: SurfaceHolder, drawingFinished: Runnable) {
        val surface = holder.surface
        val queued = queue.post {
            try {
                if (window?.surface === surface) {
                    presented = null
                    render(frames.latest)
                    // 若冷加载期间换页取消了这帧，仍为系统请求的重绘提交一张透明缓冲。
                    // 新快照已排队，不能让系统等待下一次 UI 唤醒才完成此次尺寸同步。
                    if (presented == null && window != null) guard(surface) {
                        checkNotNull(renderer).draw(TrayGLFrame(emptyList(), 1f, 0f, 1f), pixelsX, pixelsY)
                        checkNotNull(window).swap(false)
                    }
                    scheduleWarmup()
                }
            } finally {
                drawingFinished.run()
            }
        }
        if (!queued) drawingFinished.run()
    }

    private fun disconnect() {
        queue.removeCallbacks(warm)
        presented = null
        pixelsX = 0
        pixelsY = 0
        renderer = null
        window?.close()
        window = null
    }

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        target = null
        // 回调返回前必须停用借来的 Surface。队列中的旧帧会被 guard 跳过；
        // 绘制线程不等 UI，解绑后即可放行，无需等待模型和上下文回收。
        val detached = CountDownLatch(1)
        val queued = queue.post {
            try {
                window?.detach()
            } finally {
                detached.countDown()
            }
            disconnect()
        }
        if (queued) detached.await()
    }

    fun release() {
        if (closed) return
        closed = true
        target = null
        queue.post {
            disconnect()
            thread.quitSafely()
        }
    }
}
