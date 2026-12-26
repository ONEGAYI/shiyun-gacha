package com.suian.shiyungacha

import kotlin.math.roundToInt

internal data class Budget(val w: Int, val h: Int, val fps: Int, val detail: Float)

internal fun stageFrame(ns: Long): Float =
    (ns.coerceIn(0L, Take.DURATION_MS * 1_000_000L) * 6e-8)
        .toFloat().coerceAtMost(Take.LAST.toFloat())

/** 只在开演前定档。严重发热或上一轮提交间隔持续超预算就优先保证节奏。 */
internal fun pickAuto(lastP95Ms: Float?, hot: Boolean): Quality =
    if (hot || (lastP95Ms != null && lastP95Ms > 28f)) Quality.SAVER else Quality.BALANCED

internal fun dimensions(width: Int, height: Int, quality: Quality): Budget {
    require(width > 0 && height > 0)
    val target = when (quality) {
        Quality.SAVER -> 540
        Quality.FINE -> 900
        Quality.BALANCED -> 720
        Quality.AUTO -> error("先解析自动预设")
    }
    val w = minOf(width, target)
    return Budget(w, (w * height.toDouble() / width).roundToInt().coerceAtLeast(1),
        if (quality == Quality.SAVER) 30 else 60, (target - 540) / 360f)
}

/** 用绝对节拍计时：长帧只交当前帧，不在下一拍补交过期画面。 */
internal class FrameStepper(private val fps: Int) {
    private var anchor = Long.MIN_VALUE
    private var lastBeat = -1L

    fun shouldSubmit(timeNs: Long): Boolean {
        if (anchor == Long.MIN_VALUE) anchor = timeNs
        val beat = ((timeNs - anchor + 750_000L) * fps) / 1_000_000_000L
        if (beat <= lastBeat) return false
        lastBeat = beat
        return true
    }
}
