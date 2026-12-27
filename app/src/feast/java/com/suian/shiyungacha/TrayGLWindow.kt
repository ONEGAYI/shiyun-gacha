package com.suian.shiyungacha

import android.graphics.PixelFormat
import android.opengl.EGL14.*
import android.opengl.EGLConfig
import android.opengl.EGLExt
import android.opengl.GLES30.*
import android.os.Build
import android.util.Log
import android.view.Surface

/** 不与早市场景共享上下文或渲染线程。open 中途失败也可 close。 */
internal class TrayGLWindow(val surface: Surface) {
    private val display = eglGetDisplay(EGL_DEFAULT_DISPLAY)
    private var initialized = false
    private var context = EGL_NO_CONTEXT
    private var window = EGL_NO_SURFACE
    private var serving = false

    fun open() {
        val version = IntArray(2)
        requireEgl(eglInitialize(display, version, 0, version, 1), "initialize")
        initialized = true
        val config = choose(24) ?: choose(16)
            ?: error("没有透明 GLES 3 窗口配置")
        context = eglCreateContext(display, config, EGL_NO_CONTEXT,
            intArrayOf(EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE), 0)
        requireEgl(context != EGL_NO_CONTEXT, "context")
        window = eglCreateWindowSurface(display, config, surface, intArrayOf(EGL_NONE), 0)
        requireEgl(window != EGL_NO_SURFACE, "window")
        requireEgl(eglMakeCurrent(display, window, window, context), "makeCurrent")
        eglSwapInterval(display, 0) // 由界面时钟触发，而非独立的连续渲染循环。
        report(config)
    }

    private fun value(config: EGLConfig, key: Int): Int {
        val result = IntArray(1)
        requireEgl(eglGetConfigAttrib(display, config, key, result, 0), "attribute")
        return result[0]
    }

    // 窗口交给系统合成，不让窗口 MSAA 的隐式 resolve 介入 alpha 通道。
    private fun choose(depth: Int): EGLConfig? {
        val count = IntArray(1)
        val attrs = intArrayOf(EGL_RENDERABLE_TYPE, EGLExt.EGL_OPENGL_ES3_BIT_KHR,
            EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8,
            EGL_ALPHA_SIZE, 8, EGL_DEPTH_SIZE, depth, EGL_NONE)
        requireEgl(eglChooseConfig(display, attrs, 0, null, 0, 0, count, 0), "configCount")
        if (count[0] == 0) return null
        val choices = arrayOfNulls<EGLConfig>(count[0])
        requireEgl(eglChooseConfig(display, attrs, 0, choices, 0, choices.size, count, 0), "config")
        // eglChooseConfig 对采样数只约束下限，显式检查实际配置。
        return choices.filterNotNull().firstOrNull {
            value(it, EGL_SAMPLE_BUFFERS) == 0 && value(it, EGL_NATIVE_VISUAL_ID) == PixelFormat.RGBA_8888
        }
    }

    private fun report(config: EGLConfig) {
        val actual = IntArray(1)
        fun gl(key: Int): Int {
            glGetIntegerv(key, actual, 0)
            return actual[0]
        }
        Log.i("TraySurface", "window config=${value(config, EGL_CONFIG_ID)} visual=${value(config, EGL_NATIVE_VISUAL_ID)} " +
            "alpha=${gl(GL_ALPHA_BITS)} depth=${gl(GL_DEPTH_BITS)} samples=${gl(GL_SAMPLES)}")
    }

    fun swap(visible: Boolean) {
        if (Build.VERSION.SDK_INT >= 31 && serving != visible) {
            // 仅在食器出屏期间提示这块片面的目标节拍，不要求非无缝切换。
            surface.setFrameRate(if (visible) 60f else 0f, Surface.FRAME_RATE_COMPATIBILITY_DEFAULT,
                Surface.CHANGE_FRAME_RATE_ONLY_IF_SEAMLESS)
            serving = visible
        }
        requireEgl(eglSwapBuffers(display, window), "swap")
    }

    private fun requireEgl(ok: Boolean, step: String) {
        check(ok) { "EGL $step 0x${eglGetError().toString(16)}" }
    }

    // Surface 归 holder 所有。解除窗口绑定后即可结束 surfaceDestroyed 的交接。
    fun detach() {
        if (window == EGL_NO_SURFACE) return
        eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT)
        eglDestroySurface(display, window)
        window = EGL_NO_SURFACE
    }

    fun close() {
        if (initialized) {
            detach()
            if (context != EGL_NO_CONTEXT) eglDestroyContext(display, context)
            eglTerminate(display)
            eglReleaseThread()
        }
    }
}
