package com.suian.shiyungacha

/** 横向 720 单位，竖向保持像素等比；为最短的 9:16 画幅留出落印回弹量。 */
internal class PrizeLayout(height: Float) {
    val starY = height * .130f
    val titleY = height * .229f
    val sealY = height * .307f
    private val titleHeight = height * .102f

    fun fit(width: Float, height: Float) = minOf(612f / width, titleHeight / height, 1.5f)
}

/** 触纸、回弹、停稳。只读镜头帧，跳过时直接得到定格。 */
internal fun impression(n: Float, cue: Int): Float {
    val age = n - cue
    return when {
        age < 0f -> 0f
        age < 3f -> 1.04f - .16f * (1f - age / 3f) * (1f - age / 3f)
        age < 9f -> 1f + .04f * ((9f - age) / 6f) * ((9f - age) / 6f)
        else -> 1f
    }
}
