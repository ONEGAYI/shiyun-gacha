package com.suian.shiyungacha

import android.content.Context

/** 仅统计家庭版早餐摄影机真正提交的帧。桌面停留及食签墙交互不混入电影采样。 */
internal class FamilyFilm(
    private val context: Context,
    private val track: MealQuality,
    val quality: Quality,
    val budget: Budget
) {
    fun frame(index: Int) = track.frame(index, budget)

    inner class Run {
        private val updates = TextureUpdates()
        private val began = System.nanoTime()
        @Volatile private var firstMs: Long? = null
        val meter = RunMeter(context, System.currentTimeMillis(), quality, budget.w, budget.h, budget.fps)
            .also { it.attachUpdates(updates); it.start() }

        fun updated() {
            val now = System.nanoTime()
            if (firstMs == null) firstMs = (now - began) / 1_000_000
            updates.record(now)
        }

        fun finish(reason: String) {
            meter.finish(reason, firstMs)
            track.finish(budget.fps, reason, meter.intervalP95Ns)
        }
    }
}
