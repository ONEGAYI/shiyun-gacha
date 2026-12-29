package com.suian.shiyungacha

import java.io.FileNotFoundException

/** 仅开新桌时加载家庭演出。恢复待选餐和独立审片不读取这些资产。 */
internal fun familyScene(family: Boolean, meal: Meal, reveal: Boolean): FamilyScene? =
    if (family && reveal) FamilyScene.entries.single { it.meal == meal } else null

/** 缺空景、镜头表或指定音轨时撤下整套前奏，漆桌从揭晓零点开始；格式错误仍报错。 */
internal fun <T> FamilyScene.prepareOrSimple(missing: (FileNotFoundException) -> Unit, load: (FamilyScene) -> T): T? =
    try { load(this) } catch (error: FileNotFoundException) {
        missing(error)
        null
    }

internal enum class FamilyScene(
    val meal: Meal, val folder: String, val version: String, val revealMs: Int, val fps: Int
) {
    SPARROW(Meal.BREAKFAST, "sparrow", "V26.7", 10000, 30),
    NOON(Meal.LUNCH, "noon", "V22.3", 7260, 60),
    FOLD(Meal.DINNER, "fold", "V30.4", 10000, 30);

    val frames = (revealMs * fps + 999) / 1000
    fun index(elapsed: Float) = ((elapsed + revealMs) * fps / 1000f).toInt().coerceIn(0, frames - 1)

    fun sound(music: Boolean, effects: Boolean): String? = when {
        music && effects -> "$folder/mix.ogg"
        music -> "$folder/music.ogg"
        effects -> "$folder/effects.ogg"
        else -> null
    }
}

internal fun morningTrack(original: String, music: Boolean, effects: Boolean) = when {
    music && effects -> original
    music -> "triptych/music.ogg"
    effects -> "triptych/effects.ogg"
    else -> null
}

/** 入格以揭晓为零点；独立早餐审片重抽从揭盖起；家庭版整餐重抽直接入格。 */
internal class DeskShow(val short: Boolean, morningFrame: Int?, family: FamilyScene?) {
    val firstFrame = if (short && morningFrame != null) 431 else 0
    val scene = if (short) null else family
    val playTrack = morningFrame != null || scene != null
    private val lead = if (morningFrame != null) (morningFrame - firstFrame) / .06f
        else scene?.revealMs?.toFloat() ?: 0f

    private class Start(val request: Long, val media: Long, val end: Int) {
        var next = request + 32L
    }

    private var start: Start? = null
    private var offset = 0L
    private var last = 0L
    val aligning get() = start != null

    /** start() 返回不等于扬声器开始出声。只在家庭长版有播放器时，以实际走过的媒体时间锚定。 */
    fun align(ms: Long, position: Int, duration: Int) {
        if (scene == null || duration <= 0) return
        last = maxOf(last, position.toLong())
        start = Start(ms, last, duration)
    }

    fun current(ms: Long) = if (aligning) last else maxOf(last, ms - offset)

    fun tick(ms: Long, position: () -> Int): Long {
        val pending = start
        if (pending == null) {
            last = current(ms)
        } else if (ms >= pending.next) {
            pending.next = ms + 32L
            val current = position().toLong()
            last = maxOf(last, current)
            // 越过起播缓冲后即脱开播放器，曲终后的端盘继续走同一前台时钟。
            // 个别播放器若迟迟不报进度，也不能让画面永久卡在第一张。
            if (current >= pending.media + 96L || current >= pending.end || ms - pending.request >= 800L) {
                offset = ms - last
                start = null
            }
        }
        return last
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
