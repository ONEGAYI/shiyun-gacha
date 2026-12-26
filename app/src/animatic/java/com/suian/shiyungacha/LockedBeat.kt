package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.roundToInt

/** 短片的 60/120 Hz 锁相放映；音轨长度和非整倍刷新率仍走绝对时钟。 */
internal class LockedBeat(private val last: Int) {
    private companion object {
        const val MAX_PHASE_NS = 42_000_000L
    }

    private val timeline = BeatPacer(last)
    private val samples = LongArray(5)
    private var count = 0
    private var period = 0L
    private var fastWarm = 0
    private var sinceFast = 2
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
        fastWarm = 0
        sinceFast = 2
        count = 0
        lastWarm = Long.MIN_VALUE
    }

    /** 音轨尚未启动时，连续传入 6 次绝对 frameTimeNanos。 */
    fun warm(frameTimeNanos: Long) {
        if (lastWarm != Long.MIN_VALUE && count < samples.size) {
            val delta = frameTimeNanos - lastWarm
            if (delta < 12_000_000L) fastWarm++
            samples[count++] = if (delta < 12_000_000L) delta * 2 else delta
        }
        lastWarm = frameTimeNanos
    }

    private fun padding(fastStart: Boolean): Int {
        if (count < 4) return -1
        samples.sort(0, count)
        period = samples[count / 2]
        // 归一化后仅锁定接近 60 Hz 的快屏；慢屏没有额外拍可供分配。
        if (period !in 16_540_000L..16_670_000L) return -1
        // 余量两端均分。120 Hz 能在半拍上起步；60 Hz 只能对齐整拍。
        val extra = (last - start + 1) * (1e9 / (60 * period) - 1)
        if (!fastStart) return 2 * (extra / 2).roundToInt().coerceIn(0, 2)
        // 为切频预留一整格相位。若三半拍起幅已不能把片尾偏差压在 42 ms 内，则优先保片尾。
        val tail = extra * period - 1.5 * period
        return extra.roundToInt().coerceIn(0, if (tail <= MAX_PHASE_NS) 3 else 4)
    }

    // 实测预热拍长比标准整拍快约 84 μs，取差距的 1/4 作为标准拍容差。
    private fun nearStandard(ns: Long): Boolean =
        abs(ns - 1e9 / 60) <= abs(period - 1e9 / 60) / 4

    fun finished(elapsedNs: Long) = timeline.finished(elapsedNs)

    /** 三半拍过渡若要跨过一格，延后一个源格；仅在相位和末格完整拍长都有余量时使用。 */
    private fun canAbsorb(elapsedNs: Long): Boolean {
        val next = frame + 1
        if (next >= last || start + (halfBeats - pad) / 2 != next + 1) return false
        val phase = elapsedNs - (next - start) * 1e9 / 60
        val end = elapsedNs + (last - next + 1L) * period
        return abs(phase) <= MAX_PHASE_NS && !finished(end - 1)
    }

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
            // 预热快拍变整拍才可立即撤销裕量；同档必须连续两拍吻合，排除首拍延迟回摆。
            val changedMode = previous == 0L && fastWarm * 2 > count
            val confirmed = halfBeats == 4 && nearStandard(previous)
            if (step == 2 && (changedMode || confirmed) && nearStandard(elapsedNs - previous)) pad = -1

            val aligned = step in 1..3 || (step == 4 && frame == start)
            if (!aligned || abs(ticks - step) > 0.25) pad = -1

            // 仅接受快拍直接过渡或经一个整拍过渡；不把普通卡顿当成换档。
            if (step == 3 && sinceFast <= 1 && pad >= 0 && canAbsorb(elapsedNs)) pad += 2
            sinceFast = if (step == 1) 0 else sinceFast + 1
            val phase = (halfBeats - pad) * 1e9 / 120 - elapsedNs
            if (abs(phase) > MAX_PHASE_NS) pad = -1
        }
        previous = elapsedNs
        // 失锁后直到下次 reset 均跟随原时钟。旧格不补交，已提前显示的画面不倒退。
        val target = if (pad < 0 || finished(elapsedNs)) absolute else start + (halfBeats - pad) / 2
        frame = target.coerceIn(frame, last)
        return frame
    }
}
