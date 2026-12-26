package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.roundToInt

/** 短片的 60/120 Hz 锁相放映；音轨长度和非整倍刷新率仍走绝对时钟。 */
internal class LockedBeat(private val last: Int) {
    private val timeline = BeatPacer(last)
    private val samples = LongArray(5)
    private var count = 0
    private var lastWarm = Long.MIN_VALUE
    private var start = 0
    private var frame = 0
    private var previous = 0L
    private var halfBeats = 0
    private var pad = -1 // 片头多留的半拍数；负值表示只使用绝对时钟

    fun reset(start: Int = 0) {
        timeline.reset(start)
        this.start = start
        frame = start
        previous = 0L
        halfBeats = 0
        count = 0
        lastWarm = Long.MIN_VALUE
    }

    /** 音轨尚未启动时，连续传入 6 次绝对 frameTimeNanos。 */
    fun warm(frameTimeNanos: Long) {
        if (lastWarm != Long.MIN_VALUE && count < samples.size) {
            val delta = frameTimeNanos - lastWarm
            samples[count++] = if (delta < 12_000_000) delta * 2 else delta
        }
        lastWarm = frameTimeNanos
    }

    private fun padding(fastStart: Boolean): Int {
        if (count < 4) return -1
        samples.sort(0, count)
        val period = samples[count / 2]
        // 归一化后仅锁定接近 60 Hz 的快屏；慢屏没有额外拍可供分配。
        if (period !in 16_540_000L..16_670_000L) return -1
        // 余量两端均分。120 Hz 能在半拍上起步；60 Hz 只能对齐整拍。
        val extra = (last - start + 1) * (1e9 / (60 * period) - 1)
        return if (fastStart) extra.roundToInt().coerceIn(0, 4) else 2 * (extra / 2).roundToInt().coerceIn(0, 2)
    }

    fun finished(elapsedNs: Long) = timeline.finished(elapsedNs)

    /** 只收音轨起点以来的相对 vsync 纳秒数。 */
    fun advance(elapsedNs: Long): Int {
        if (elapsedNs <= previous || frame == last) return frame
        val absolute = timeline.advance(elapsedNs)
        if (previous == 0L) pad = padding(elapsedNs < 12_000_000L)
        if (pad >= 0) {
            // 半拍为单位，120→60 切换时不重设原点。
            val ticks = (elapsedNs - previous) * 120.0 / 1e9
            val step = ticks.roundToInt()
            halfBeats += step
            // 预热后若面板降至标准拍长，首个完整拍已到期，不能继续占用片头裕量。
            if (pad > 0 && halfBeats == 2 && elapsedNs >= 1_000_000_000L / 60) pad = -1
            val error = (halfBeats - pad) / 120.0 - elapsedNs / 1e9
            // 对齐失败、长卡顿或连续相位误差超过 42 ms 时解锁。
            // 切频时相邻回调可能隔三个半拍。片头仍在首格时，双拍也能由预留量吸收。
            val aligned = step in 1..3 || (step == 4 && frame == start)
            if (!aligned || abs(ticks - step) > 0.25 || abs(error) > 0.042) pad = -1
        }
        previous = elapsedNs
        // 失锁后直到下次 reset 均跟随原时钟。旧格不补交，已提前显示的画面不倒退。
        val target = if (pad < 0 || finished(elapsedNs)) absolute else start + (halfBeats - pad) / 2
        frame = target.coerceIn(frame, last)
        return frame
    }
}
