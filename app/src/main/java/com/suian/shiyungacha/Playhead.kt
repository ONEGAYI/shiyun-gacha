package com.suian.shiyungacha

/** 只有留在首页揭晓的旧试演才用本地电影。家庭版由独立的开席页准备三餐。 */
internal class HomeFilmWarmup(private val localDraw: Boolean) {
    private var ready = false

    inline fun idle(nanos: Long, warmNext: () -> Boolean, primeSound: () -> Unit) {
        if (!localDraw || ready || nanos <= 340_000_000L) return
        ready = warmNext()
        if (ready) primeSound()
    }

    inline fun prepare(load: () -> Unit): Boolean {
        check(localDraw) { "家庭版应由开席页揭晓" }
        if (ready) return true
        load()
        ready = true
        // 从下一次真实垂直同步起算，不把首次加载时间算进流星下落。
        return false
    }
}

/** 同一个时钟驱动镜头、表演、星与雾。若接触拍被跳掉，先交这张，下一拍即追上真实时钟。 */
internal class Playhead {
    private var firstAttempt: Long? = null
    private var firstFrame: Long? = null
    private var lastSubmitted = -1f
    private val duration = Take.DURATION_MS * 1_000_000L
    val started get() = firstFrame != null

    fun elapsed(now: Long): Long = (now - (firstFrame ?: now)).coerceAtLeast(0L)

    fun frame(now: Long): Float {
        val n = stageFrame(elapsed(now))
        return when {
            lastSubmitted < 240f && n in 240f..245f -> 240f
            lastSubmitted < 288f && n in 288f..293f -> 288f
            // 251 和 252 是闪光中的两台机位，不能在中间造出一帧穿越镜头。
            n>251f && n<252f -> if(n<251.5f) 251f else 252f
            else -> n
        }
    }

    fun submitted(now: Long, success: Boolean, readyNs: Long = now) {
        if (firstAttempt == null) firstAttempt = now
        if (!success) return
        // 首次申请音频和交换链可能跨过多个刷新周期。此后只用屏幕时钟，不随渲染耗时漂移。
        if (firstFrame == null) firstFrame = maxOf(now,readyNs)
        lastSubmitted = frame(now)
    }

    fun ending(now: Long): String? = when {
        lastSubmitted >= Take.LAST && elapsed(now) >= duration -> "complete"
        !started && now - (firstAttempt ?: now) > 1_000_000_000L -> "error"
        elapsed(now) > duration + 900_000_000L -> "error"
        else -> null
    }
}
