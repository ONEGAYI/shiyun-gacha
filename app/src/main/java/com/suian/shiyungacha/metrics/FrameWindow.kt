package com.suian.shiyungacha

import java.util.Locale
import kotlin.math.roundToLong

/** UI 线程记录纹理更新回调，渲染线程在结束时取快照。 */
internal class TextureUpdates {
    // 每页 2 KiB。通常一页够用，超长演出也不在回调里整体扩容。
    private val pages = mutableListOf(LongArray(PAGE_SIZE))
    private var count = 0
    private var lastNs = 0L

    @Synchronized
    fun record(nowNs: Long) {
        if (count > 0) {
            val index = count - 1
            if (index / PAGE_SIZE == pages.size) pages.add(LongArray(PAGE_SIZE))
            pages.last()[index % PAGE_SIZE] = nowNs - lastNs
        }
        count++
        lastNs = nowNs
    }

    fun stats(): TextureStats {
        val gaps = synchronized(this) {
            if (count < 2) return TextureStats(count, null, null)
            LongArray(count - 1) { pages[it / PAGE_SIZE][it % PAGE_SIZE] }
        }
        gaps.sort()
        return TextureStats(gaps.size + 1, gaps.p95(), gaps.last())
    }

    private companion object {
        const val PAGE_SIZE = 256
    }
}

internal data class TextureStats(val count: Int, val intervalP95Ns: Long?, val intervalMaxNs: Long?)

// 最近秩：升序第 ceil(0.95 × n) 项。
private fun LongArray.p95() = if (isEmpty()) null else this[size - size / 20 - 1]

/** 首末回调限定观测窗口；时间戳是目标节拍时间，不是 GPU 完工时间。 */
internal class FrameWindow(private val targetFps: Int) {
    private var cpu = LongArray(targetFps * 3 + 1)
    private var intervals = LongArray(cpu.size)
    private var attempts = 0
    private var submitted = 0
    private var first = 0L
    private var last = 0L
    private var lastSubmission = 0L

    fun frame(frameTimeNs: Long, submitted: Boolean, cpuNs: Long) {
        if (attempts == 0) first = frameTimeNs
        last = frameTimeNs
        if (attempts == cpu.size) {
            cpu = cpu.copyOf(cpu.size * 2)
            intervals = intervals.copyOf(cpu.size)
        }
        cpu[attempts++] = cpuNs
        if (submitted) {
            if (this.submitted > 0) intervals[this.submitted - 1] = frameTimeNs - lastSubmission
            lastSubmission = frameTimeNs
            this.submitted++
        }
    }

    fun stats(firstUpdateMs: Long? = null, updates: TextureStats? = null): FrameStats {
        // 整段取整，避免 90 Hz 屏跑 60 帧时长短相间的间隔被逐个取整。
        val beats = 1 + ((last - first) * (targetFps / 1e9)).roundToLong()
        val missed = if (attempts == 0) null else maxOf(beats, attempts.toLong()) - submitted
        val gaps = intervals.copyOf(maxOf(0, submitted - 1)).apply { sort() }
        val costs = cpu.copyOf(attempts).apply { sort() }
        return FrameStats(
            targetFps, attempts, submitted, missed, gaps.p95(), gaps.lastOrNull(), costs.p95(),
            firstUpdateMs?.takeIf { it >= 0 }, updates,
        )
    }
}

internal data class FrameStats(
    val targetFps: Int,
    val attempts: Int,
    val submitted: Int,
    val missed: Long?,
    val intervalP95Ns: Long?,
    val intervalMaxNs: Long?,
    val cpuP95Ns: Long?,
    val firstUpdateMs: Long?,
    val updates: TextureStats?,
) {
    private val firstUpdate = "首画等待 " + (firstUpdateMs?.let { "$it ms" } ?: "未采到")

    fun compact() = "$firstUpdate · 提交 $submitted/$attempts · 估计漏拍 ${missed ?: "未知"} · 提交间隔 P95 ${ms(intervalP95Ns)}"

    fun record(
        drawId: Long, quality: Quality, width: Int, height: Int, reason: String,
        elapsedMs: Long, pssKiB: Int?, thermal: Int?, backgroundFrames: Int? = null,
        meal: Meal = Meal.BREAKFAST,
    ): String {
        // 只记录预设的结束类型，绝不把错误消息或任意字符串带进报告。
        val ending = when (reason.lowercase()) {
            "complete", "completed", "finish", "完整", "完成", "播完", "完整播放" -> "播完"
            "skip", "skipped", "跳过", "跳过动画" -> "跳过"
            "error", "failed", "异常", "失败" -> "异常"
            "cancel", "pause", "中断", "取消", "暂停" -> "中断"
            else -> "其他"
        }
        val memory = pssKiB?.takeIf { it > 0 }?.let { decimal(it / 1024.0) + " MiB" } ?: "未知"
        val heat = thermal?.let { heatLevels.getOrNull(it) } ?: "未知"
        if (backgroundFrames != null) return """
            #$drawId · ${meal.title} · ${meal.sceneTitle()} · ${quality.title} · $ending · $elapsedMs ms
            画布 ${width}×$height · 场景时标 $targetFps 帧/秒
            $firstUpdate · 空景绘制 $submitted/$backgroundFrames
            新帧间隔 P95 ${ms(intervalP95Ns)} · 最长 ${ms(intervalMaxNs)}
            画布指令耗时 P95 ${ms(cpuP95Ns)}
            PSS $memory · 热状态 $heat
        """.trimIndent()
        return """
            #$drawId · ${quality.title} · $ending · $elapsedMs ms
            ${width}×$height · 目标 $targetFps 帧/秒
            $firstUpdate
            纹理更新 ${updates?.let { "${it.count} 次" } ?: "未知"}
            更新间隔 P95 ${ms(updates?.intervalP95Ns)} · 最长 ${ms(updates?.intervalMaxNs)}
            提交 $submitted/$attempts · 估计漏拍 ${missed ?: "未知"}
            提交间隔 P95 ${ms(intervalP95Ns)} · 最长 ${ms(intervalMaxNs)}
            CPU 侧 P95 ${ms(cpuP95Ns)}
            PSS $memory · 热状态 $heat
        """.trimIndent()
    }

    private fun ms(ns: Long?) = ns?.let { decimal(it / 1e6) + " ms" } ?: "未知"
    private fun decimal(value: Double) = String.format(Locale.ROOT, "%.1f", value)

    private companion object {
        // PowerManager.THERMAL_STATUS_NONE .. THERMAL_STATUS_SHUTDOWN
        val heatLevels = listOf("无限制", "轻度", "中度", "严重", "危急", "紧急", "关机")
    }
}

private fun Meal.sceneTitle() = when (this) {
    Meal.BREAKFAST -> "早雀打滑"
    Meal.LUNCH -> "一匙载舟"
    Meal.DINNER -> "折夜成席"
}
