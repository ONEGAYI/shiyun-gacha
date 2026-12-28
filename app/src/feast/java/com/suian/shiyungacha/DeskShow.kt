package com.suian.shiyungacha

internal fun morningTrack(original: String, music: Boolean, effects: Boolean) = when {
    music && effects -> original
    music -> "triptych/music.ogg"
    effects -> "triptych/effects.ogg"
    else -> null
}

/** 入格以揭晓为零点；独立早餐审片重抽从揭盖起；家庭版整餐重抽直接入格。 */
internal class DeskShow(val short: Boolean, morningFrame: Int?, noonReveal: Float?, useSparrow: Boolean = false) {
    val firstFrame = if (short && morningFrame != null) 431 else 0
    val noon = !short && noonReveal != null
    val sparrow = !short && useSparrow
    val playTrack = morningFrame != null || noon || sparrow
    private val lead = when {
        morningFrame != null -> (morningFrame - firstFrame) / .06f
        noon -> checkNotNull(noonReveal)
        sparrow -> SparrowClock.REVEAL
        else -> 0f
    }

    fun frame(ms: Long) = firstFrame + ms * .06f
    fun elapsed(ms: Long) = ms - lead
}

/** 所有可见动效共享前台时钟，短暂离开不推进揭晓、换盘或点击反馈。 */
internal class DeskClock(private val uptime: () -> Long) {
    private var away = 0L
    private var stopped: Long? = null
    val paused get() = stopped != null

    fun now() = (stopped ?: uptime()) - away
    fun pause() { if (!paused) stopped = uptime() }
    fun resume() {
        stopped?.let { away += uptime() - it }
        stopped = null
    }
}
