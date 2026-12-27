package com.suian.shiyungacha

import android.opengl.GLES30.*
import android.util.Log

/** 保持 EGL 窗口单采样。只为有食器的帧分配、复用同尺寸的离屏颜色和深度。 */
internal class TrayGLResolve {
    companion object {
        // RGBA8 + D24 按每采样 8 字节、总计 40 MiB 预算。0 表示直接绘制到窗口。
        private const val MAX_SAMPLES = 40L * 1024 * 1024 / 8
        fun samples(width: Int, height: Int, color: IntArray, depth: IntArray): Int {
            val pixels = width.toLong() * height
            return when {
                pixels <= MAX_SAMPLES / 4 && 4 in color && 4 in depth -> 4
                pixels <= MAX_SAMPLES / 2 && 2 in color && 2 in depth -> 2
                else -> 0
            }
        }
    }

    private val fbo = IntArray(1)
    private val buffers = IntArray(2)
    private val depthAttachment = intArrayOf(GL_DEPTH_ATTACHMENT)
    private val windowDepth = intArrayOf(GL_DEPTH)
    private var width = 0
    private var height = 0
    private var first = false

    private fun counts(format: Int): IntArray {
        val n = IntArray(1)
        glGetInternalformativ(GL_RENDERBUFFER, format, GL_NUM_SAMPLE_COUNTS, 1, n, 0)
        if (n[0] <= 0) return IntArray(0)
        val values = IntArray(n[0])
        glGetInternalformativ(GL_RENDERBUFFER, format, GL_SAMPLES, values.size, values, 0)
        return values
    }

    private fun discard() {
        glBindFramebuffer(GL_FRAMEBUFFER, 0)
        glDeleteFramebuffers(1, fbo, 0)
        glDeleteRenderbuffers(2, buffers, 0)
        fbo[0] = 0
        buffers.fill(0)
    }

    private fun resize(w: Int, h: Int) {
        if (fbo[0] != 0) discard()
        width = w
        height = h
        val n = samples(w, h, counts(GL_RGBA8), counts(GL_DEPTH_COMPONENT24))
        if (glGetError() != GL_NO_ERROR || n == 0) {
            Log.i("TraySurface", "${w}x$h direct")
            return
        }
        glGenFramebuffers(1, fbo, 0)
        glBindFramebuffer(GL_FRAMEBUFFER, fbo[0])
        glGenRenderbuffers(2, buffers, 0)
        fun attach(index: Int, format: Int, slot: Int) {
            glBindRenderbuffer(GL_RENDERBUFFER, buffers[index])
            glRenderbufferStorageMultisample(GL_RENDERBUFFER, n, format, w, h)
            glFramebufferRenderbuffer(GL_FRAMEBUFFER, slot, GL_RENDERBUFFER, buffers[index])
        }
        attach(0, GL_RGBA8, GL_COLOR_ATTACHMENT0)
        attach(1, GL_DEPTH_COMPONENT24, GL_DEPTH_ATTACHMENT)
        glBindRenderbuffer(GL_RENDERBUFFER, 0)
        val status = glCheckFramebufferStatus(GL_FRAMEBUFFER)
        val error = glGetError()
        if (status != GL_FRAMEBUFFER_COMPLETE || error != GL_NO_ERROR) {
            Log.w("TraySurface", "MSAA unavailable: status=$status error=$error, direct")
            discard()
        } else {
            first = true
            Log.i("TraySurface", "${w}x$h RGBA8+D24 samples=$n")
        }
    }

    fun begin(w: Int, h: Int) {
        if (width != w || height != h) resize(w, h)
        glBindFramebuffer(GL_FRAMEBUFFER, fbo[0])
    }

    /** 第一次 resolve 若被驱动拒绝，当帧直接重画；同一尺寸不再反复尝试。 */
    fun finish(): Boolean {
        if (fbo[0] == 0) {
            glInvalidateFramebuffer(GL_FRAMEBUFFER, 1, windowDepth, 0)
            return true
        }
        glInvalidateFramebuffer(GL_FRAMEBUFFER, 1, depthAttachment, 0)
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER, 0)
        glBlitFramebuffer(0, 0, width, height, 0, 0, width, height, GL_COLOR_BUFFER_BIT, GL_NEAREST)
        glBindFramebuffer(GL_READ_FRAMEBUFFER, 0)
        if (first) {
            first = false
            val error = glGetError()
            if (error != GL_NO_ERROR) {
                Log.w("TraySurface", "MSAA resolve error=$error, direct")
                discard()
                return false
            }
        }
        return true
    }
}
