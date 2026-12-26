package com.suian.shiyungacha

/** 用本次结果的出现时间续接余汽；切换到新的抽取结果才换时间原点。 */
internal class ResultSteam {
    private var id: Long? = null
    private var entered = 0L

    fun reveal(drawId: Long, now: Long): Float {
        if (id!=drawId) {
            id=drawId
            entered=now
        }
        return seconds(now)
    }

    fun seconds(now: Long): Float {
        val wait=if (id==null) 0L else (now-entered).coerceAtLeast(0L)
        return Take.DURATION_MS/1000f+wait/1e9f
    }
}

/** 首页与再抽共用同一次升汽。传感器以画心为原点，1600 高，向上为正。 */
internal object FirstLight {
    const val JOIN = 22f
    const val CLEAR = 39f
    enum class Source { MARKET, RESULT, FILM }

    fun reprise(previous: Draw?, next: Draw): Boolean? =
        previous?.takeIf { it.meal==Meal.BREAKFAST && it.id!=next.id }?.let { it.dish=="茶叶蛋" }

    fun source(n: Float, previousEgg: Boolean?) = when {
        n>=JOIN -> Source.FILM
        previousEgg!=null -> Source.RESULT
        else -> Source.MARKET
    }

    // 向下蓄一点力，再猛然推入。揭开一条缝，正式开盖留到触梁时。
    fun aim(n:Float) = Portico.AIM - .093f*smooth(0f,5f,n) +
        .37f*smooth(5f,13f,n) + 2.13f*smooth(10f,22f,n)

    fun zoom(n: Float) = 1f - .021f*smooth(0f,5f,n) + .65f*smooth(5f,24f,n)
    fun lift(n: Float) = .043f*smooth(3f,11f,n) + .025f*smooth(13f,22f,n)

    // 两边各留一格 30 Hz 的全遮挡容差，卷边的速度由同一条时间轴驱动。
    fun cover(n: Float) = smooth(2f,20f,n)*smooth(CLEAR,24.5f,n)

    // 升降弧线的收尾控制点按原片 F22 位置与切线校准；过接点后直接跟随原轨。
    private fun arc(n: Float, a: Float,b: Float,c: Float,d: Float): Float {
        val t=((n-6f)/(JOIN-6f)).coerceIn(0f,1f)
        val u=1f-t
        return u*u*u*a+3f*u*t*(u*b+t*c)+t*t*t*d
    }

    fun x(n: Float) = arc(n,26f,-6f,159f,137.51f)
    fun y(n: Float) = arc(n,-36f,1f,416f,339.75f)
}
