package com.suian.shiyungacha

import android.content.Context
import android.os.Build
import android.os.PowerManager

/** 与家庭首页同档位。每次入席定一次，调档不能改变摄影机和乐句的时间轴。 */
internal class MealQuality {
    @Volatile private var last60P95Ms: Float? = null

    fun choose(requested: Quality, hot: Boolean) =
        if (requested == Quality.AUTO) pickAuto(last60P95Ms, hot) else requested

    fun choose(context: Context, requested: Quality): Quality {
        val hot = Build.VERSION.SDK_INT >= 29 && runCatching {
            (context.getSystemService(PowerManager::class.java)?.currentThermalStatus ?: 0) >=
                PowerManager.THERMAL_STATUS_SEVERE
        }.getOrDefault(false)
        return choose(requested, hot)
    }

    fun finish(fps: Int, reason: String, p95Ns: Long?) {
        if (fps == 60 && reason == "complete" && p95Ns != null) last60P95Ms = p95Ns / 1_000_000f
    }

    fun frame(index: Int, budget: Budget) =
        if (budget.fps == 30 && index < 573) index - index % 2 else index
}
