package com.suian.shiyungacha

import kotlin.math.ceil

internal data class TrayGLFrame(
    val items: List<TrayItem>, val viewHeight: Float, val clipTop: Float, val clipBottom: Float
) {
    fun glBottom(h: Int) = h - (clipBottom * h / viewHeight).toInt().coerceIn(0, h)
    fun glHeight(h: Int): Int {
        val top = ceil(clipTop * h / viewHeight).toInt().coerceIn(0, h)
        return (h - top - glBottom(h)).coerceAtLeast(0)
    }
}

/** 一个待处理的唤醒，帧被更新而不排队。消费之后保留快照，供尺寸改变或重接时重画。 */
internal class TrayGLFrames {
    @Volatile var latest = TrayGLFrame(emptyList(), 1f, 0f, 1f)
        private set
    private var pending = false

    @Synchronized fun offer(frame: TrayGLFrame): Boolean {
        if (latest == frame) return false
        latest = frame
        if (pending) return false
        pending = true
        return true
    }

    @Synchronized fun take(): TrayGLFrame {
        pending = false
        return latest
    }

    // 同一段运动允许刚画完的帧出屏。切到空层或重新上菜时，旧状态不可再覆盖新页面。
    fun mayPresent(frame: TrayGLFrame) = frame.items.isEmpty() == latest.items.isEmpty()
}
