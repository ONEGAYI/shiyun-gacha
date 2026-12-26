package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.math.sqrt

/** 输入单位是页和页/秒。手指、松手吸附、点选远处奖池共用一个连续坐标。 */
internal class MarketScroll private constructor(
    val position: Float,
    val glide: Glide? = null,
    private val anchor: Int? = null,
    private val raw: Float? = null,
) {
    constructor(page: Int) : this(page.toFloat())

    fun ready(page: Int) = anchor == null && glide == null && position == page.toFloat()

    fun grab() = MarketScroll(position, anchor = position.roundToInt())

    fun drag(delta: Float, last: Int): MarketScroll {
        if (anchor == null) return this
        // 中途接管回弹时反解边缘阻力，再累加手指位移，避免二次压缩。
        val edge = position.coerceIn(0f, last.toFloat())
        val stretch = position - edge
        val x = (raw ?: (edge + stretch / (1f - abs(stretch) / LIMIT))) + delta
        val inside = x.coerceIn(0f, last.toFloat())
        val over = x - inside
        val shown = inside + over / (1f + abs(over) / LIMIT)
        return MarketScroll(shown, anchor = anchor, raw = x)
    }

    fun release(velocity: Float, last: Int): MarketScroll {
        if (anchor == null) return this
        val travel = position - anchor
        val step = when {
            velocity >= FLICK -> if (travel >= 0f) 1 else 0
            velocity <= -FLICK -> if (travel <= 0f) -1 else 0
            travel >= SWITCH -> 1
            travel <= -SWITCH -> -1
            else -> 0
        }
        return select((anchor + step).coerceIn(0, last), velocity)
    }

    fun select(page: Int, velocity: Float = 0f): MarketScroll =
        if (abs(position - page) < .0001f) MarketScroll(page)
        else MarketScroll(position, Glide(position, page, velocity))

    fun at(fraction: Float): MarketScroll {
        val plan = glide ?: return this
        return if (fraction >= 1f) MarketScroll(plan.page)
        else MarketScroll(plan.sample(fraction), plan)
    }

    class Glide(private val start: Float, val page: Int, velocity: Float) {
        private val distance = page - start
        private val speed = (if (distance < 0) -velocity else velocity).coerceIn(0f, 8f)
        val millis = ((110f + 355f * sqrt(abs(distance))) / (1f + speed * .11f))
            .roundToInt().coerceIn(105, 1400)
        private val slope = (speed * millis / (1000f * abs(distance))).coerceAtMost(3f)

        // 四次曲线：起点接续释放速度，终点速度和加速度都为零。限制斜率避免越过目的地。
        fun sample(t: Float): Float {
            val u = 1f - t
            return page - distance * u * u * u * (1f + (3f - slope) * t)
        }
    }

    private companion object {
        const val LIMIT = .10f
        const val SWITCH = .54f
        const val FLICK = .90f
    }
}
