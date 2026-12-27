package com.suian.shiyungacha

/** 菜与食器共用中心和宽度。angle 为屏幕内角度；tilt 从低机位过渡到俯视。 */
internal data class FlightPose(
    val x: Float, val y: Float, val width: Float, val angle: Float,
    val tilt: Float, val alpha: Float, val lift: Float, val land: Float
)

/** F443 为零点。全部按累计毫秒取样，跳帧、回看和直接揭晓走同一条轨迹。 */
internal object FeastMotion {
    private const val FIRST_HIT = 1760f
    private const val RELEASE = 1100f
    private const val NAME = 320f
    private const val HOLD = 100f

    // 长墙只压缩后续节拍；首盘仍有完整的抛接，最密时每盘也有 36 帧（60 fps）。
    private fun beat(count: Int) = 1050f - 75f * (count - 3).coerceIn(0, 6)

    fun span(count: Int): Float =
        if (count <= 0) 0f else FIRST_HIT + (count - 1) * beat(count) + NAME + HOLD

    fun pose(
        ms: Float, index: Int, count: Int,
        sx: Float, sy: Float, sw: Float, tx: Float, ty: Float, tw: Float
    ): FlightPose {
        require(index in 0 until count)
        val first = index == 0
        val step = beat(count)
        val hit = FIRST_HIT + index * step
        val start = if (first) 0f else hit - step
        if (first && ms <= 0f) return FlightPose(sx, sy, sw, 0f, 0f, 0f, 0f, 0f)
        if (ms >= hit + NAME) return FlightPose(tx, ty, tw, 0f, 1f, 1f, 0f, 1f)

        val side = ((tx - sx) / (.3f * sw)).coerceIn(-1f, 1f)
        if (first && ms < 540f) {
            // 一次重力短抛。接盘之后只卸力，不再离开支点。
            val u = ms / 540f
            val toss = 4f * u * (1f - u)
            return FlightPose(
                sx - side * .02f * sw * toss, sy - .28f * sw * toss,
                sw * (1f + .058f * toss), -side * 2.4f * toss,
                0f, ease(ms / 90f), .72f * toss, 0f
            )
        }

        val release = if (first) RELEASE else start + .36f * step
        val back = if (first) .035f else .012f
        val down = if (first) .045f else .005f
        val size = if (first) 1.04f else .70f
        if (ms < release) {
            if (first) {
                val brake = (1f - (ms - 540f) / 75f).coerceAtLeast(0f)
                val relax = ease((ms - 615f) / 315f)
                val load = ease((ms - 930f) / 170f)
                val drop = .036f * (1f - brake * brake * brake) - .048f * relax
                return FlightPose(
                    sx - side * sw * back * load, sy + sw * (drop + (down + .012f) * load),
                    sw * (1f + (size - 1f) * load), -side * .9f * load,
                    0f, 1f, 0f, 0f
                )
            }
            // 后盘在前盘触格时才出笼。缩小景别、压低起势，把上排留给已落位的盘。
            val u = (ms - start) / (release - start)
            val rise = ease(u / .55f)
            val load = ease((u - .55f) / .45f)
            return FlightPose(
                sx - side * sw * back * load, sy + sw * (.10f - .15f * rise + (.05f + down) * load),
                sw * (.5f + (size - .5f) * rise), -side * .9f * load,
                0f, ease(u / .40f), .25f * (rise - load), 0f
            )
        }

        // 触格后沿原方向多走约 1 dp，随即收稳；名字与金波在这时才起。
        val drift = 1f - ease((ms - hit) / 170f)
        val stopX = tx + side * tw * .009f * drift
        val stopY = ty + tw * .008f * drift
        if (ms >= hit) {
            return FlightPose(stopX, stopY, tw, side * .42f * drift,
                1f, 1f, 0f, ease((ms - hit) / NAME))
        }

        // 首盘先向镜头送出，再沿弧线缩远；后盘先分向两侧，再进入上排。
        val t = (ms - release) / (hit - release)
        val arc = 4f * t * (1f - t)
        val lift = arc * arc
        val x = if (first) ease(t) else ease(t / .8f)
        val y = if (first) ease(t) else ease((t - .1f) / .9f)
        val near = sw * (size + (if (first) .035f else .015f) * ease(t / .15f))
        return FlightPose(
            mix(sx - side * sw * back, stopX, x),
            mix(sy + sw * down, stopY, y) - sw * (if (first) .24f else .08f) * lift,
            mix(near, tw, ease((t - .15f) / .85f)),
            side * (mix(-.9f, .42f, x) + 2.6f * lift),
            ease((t - .04f) / .74f), 1f, lift, 0f
        )
    }

    private fun mix(a: Float, b: Float, t: Float) = a + (b - a) * t

    private fun ease(u: Float): Float {
        val t = u.coerceIn(0f, 1f)
        return t * t * (3f - 2f * t)
    }
}
