package com.suian.shiyungacha

/** 60 fps 放映时钟。每次播放以首个 vsync 为原点，后续传入 frameTimeNanos 与原点的差。 */
internal class BeatPacer(private val last: Int) {
    private companion object {
        const val FPS = 60L
        const val SECOND = 1_000_000_000L
    }

    private var start = 0
    private var frame = 0
    private var previousNs = 0L

    /** 暂停时停止送拍；续播或重播时与音轨一起定位到起始格。 */
    fun reset(start: Int = 0) {
        require(start in 0..last)
        this.start = start
        frame = start
        previousNs = 0L
    }

    /** 末格也占一拍。向上取整到纳秒，不因提前选格而截短音轨。 */
    fun finished(elapsedNs: Long): Boolean =
        elapsedNs >= ((last - start + 1L) * SECOND + FPS - 1) / FPS

    fun advance(elapsedNs: Long): Int {
        if (elapsedNs <= previousNs || frame == last) return frame
        if (finished(elapsedNs)) {
            frame = last
            return frame
        }

        // 以 1/6 格为提前容差，阈值在 90 Hz 的 2/3 格与整格之间，120 Hz 半格不抢跑。
        val phase = elapsedNs * FPS
        val due = start + (phase / SECOND).toInt()
        val early = start + ((phase + SECOND / 6) / SECOND).toInt()

        // 相邻拍略有漂移时，优先给已到期的一格，不为提前出下一格而跳过它。
        // 若已隔开至少 1.5 格，按绝对时间落位，不补旧格。
        val adjacent = (elapsedNs - previousNs) * FPS < SECOND * 3 / 2
        frame = if (adjacent && due == frame + 1) due else early.coerceAtMost(last)
        previousNs = elapsedNs
        return frame
    }
}
