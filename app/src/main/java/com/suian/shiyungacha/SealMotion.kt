package com.suian.shiyungacha

import kotlin.math.PI
import kotlin.math.sin

/** 落印帧、720 宽画布上的中心、印模倍率和偏转弧度。 */
internal data class Stamp(val beat: Int, val x: Float, val y: Float, val size: Float, val angle: Float)

/** 朱砂拓印沿用第一支的放映帧。取景和实时播放都能直接跳到任意一帧。 */
internal object SealMotion {
    private data class Cue(val source: Float, val frame: Float)

    private val cues = listOf(
        Cue(420f, 500f), Cue(426f, 510f), Cue(456f, 551f),
        Cue(471f, 570f), Cue(494f, 589f), Cue(561f, 683f)
    )

    /** 仅供其他分镜和家庭版换算。家庭版镜头停在 n=471，此时末字必须已经落定。 */
    fun frame(source: Float): Float {
        if (source <= cues.first().source) return cues.first().frame
        for (i in 1..cues.lastIndex) {
            val end = cues[i]
            if (source <= end.source) {
                val start = cues[i - 1]
                val t = (source - start.source) / (end.source - start.source)
                return start.frame + (end.frame - start.frame) * t
            }
        }
        return cues.last().frame
    }

    fun front(frame: Float): Float = 62f + (frame - 503f) * 14.4f

    fun lift(frame: Float): Float =
        if (frame <= 570f) 0f else (-1.6 * sin((frame - 570f) * PI / 52)).toFloat()

    val stamps = listOf(
        Stamp(510, 169f, 231f, .73f, -.24f),
        Stamp(518, 254f, 206f, .86f, -.10f),
        Stamp(526, 347f, 188f, 1f, -.03f),
        Stamp(534, 441f, 173f, .86f, -.07f),
        Stamp(542, 524f, 157f, .73f, .09f)
    )

    private fun ease(progress: Float): Float {
        val t = progress.coerceIn(0f, 1f)
        return t * t * (3f - 2f * t)
    }

    fun starScale(frame: Float, stamp: Stamp): Float {
        val age = frame - stamp.beat
        if (age < 0f) return 0f
        // 头四帧从 125% 压到 93%，再用六帧回弹到印模原尺寸。
        val press = .32f * (1f - ease(age / 4f))
        val dent = .07f * (1f - ease((age - 4f) / 6f))
        return stamp.size * (1f + press - dent)
    }

    fun starAlpha(frame: Float, stamp: Stamp): Float {
        val age = frame - stamp.beat
        return if (age < 0f) 0f else ease((age + 1f) / 4f)
    }

    private fun letterAge(frame: Float, index: Int) = frame - 550f - 4f * index

    fun letterAlpha(frame: Float, index: Int): Float = ease(letterAge(frame, index) / 8f)

    /** 从左上角滑入，返回初始位移 (-10, -14) 的剩余比例。 */
    fun letterOffset(frame: Float, index: Int): Float = 1f - ease(letterAge(frame, index) / 12f)
}
