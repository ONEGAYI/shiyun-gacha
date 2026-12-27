package com.suian.shiyungacha

import kotlin.math.abs

/** F443 为揭晓零点，hit 是盘足触桌的时刻。所有姿态都可直接跳帧采样。 */
internal object TableService {
    private const val FIRST_HIT = 1900f
    private const val PITCH = 41f
    private const val DEPTH = 3.6f
    private const val CLEAR = 620f
    private const val SWAP_HIT = 1310f
    const val exchangeMs = SWAP_HIT + 350f

    fun hit(index: Int, count: Int): Float {
        require(index in 0 until count)
        // 一长一短成对送上；长墙只加快后盘，不挤占第一眼和末盘收势。
        val beat = 1110f - 80f * (count - 4).coerceIn(0, 6)
        return FIRST_HIT + index * beat + (index % 2) * 40f
    }

    fun span(count: Int): Float = if (count <= 0) 0f else hit(count - 1, count) + 440f

    fun serve(
        ms: Float, index: Int, count: Int, tx: Float, ty: Float, tw: Float, h: Float
    ): TrayPose {
        val touch = hit(index, count)
        val start = if (index == 0) 0f else hit(index - 1, count)
        val route = if (index == 0) Route.REVEAL else Route.NEXT
        return deliver(ms - touch, touch - start, route, tx, ty, tw, h)
    }

    fun exchange(
        ms: Float, outgoing: Boolean, tx: Float, ty: Float, tw: Float, h: Float
    ): TrayPose {
        if (!outgoing) return deliver(ms - SWAP_HIT, SWAP_HIT - CLEAR, Route.REPLACE, tx, ty, tw, h)
        if (ms <= 0f) return rest(tx, ty, tw)

        // 先挑离，再沿本侧撤走。单列左出右入，双列的路径不穿过另一格。
        val side = if (tx <= 180f) -1f else 1f
        val pick = smooth(ms, 18f, 213f)
        val draw = smooth(ms, 95f, 495f)
        val leave = smooth(ms, 145f, CLEAR)
        val depth = DEPTH - .84f * draw
        val width = DEPTH * tw / depth
        val lift = .175f * width * pick
        val tableY = ty + .32f * tw * draw + .50f * lift * (1f - leave * leave)
        val edge = 180f - abs(tx - 180f) + .8f * tw * DEPTH / (DEPTH - .84f)
        val x = tx + side * (edge * leave - .022f * tw * pick * (1f - draw))
        return TrayPose(
            x, tableY - lift, width,
            PITCH - 17f * draw, side * (15f * draw - 3f * pick), side * 2.7f * pick, 1.8f * draw,
            depth, lift, 1f - smooth(ms, CLEAR - 45f, CLEAR), 1f - pick,
            side * (.006f * pick - .016f * draw + .014f * leave), -.008f * (pick - leave)
        )
    }

    private enum class Route { REVEAL, NEXT, REPLACE }

    private fun deliver(
        dt: Float, duration: Float, route: Route, tx: Float, ty: Float, tw: Float, h: Float
    ): TrayPose {
        val first = route == Route.REVEAL
        val side = if (first) {
            if (tx <= 180f) 1f else -1f
        } else if (tx < 180f) -1f else 1f
        if (dt >= 0f) return settle(dt, side, tx, ty, tw)

        // 先托起再往近处递，压低视线；手腕先拐，盘足随之送远，最后才松手。
        val u = (1f + dt / duration).coerceAtLeast(0f)
        val take = if (first) smooth(u, .055f, .245f) else 1f
        val reach = smooth(u, if (first) .21f else .05f, .52f)
        val away = if (route == Route.REPLACE) smooth(u, .41f, .87f) else smooth(u, .49f, .945f)
        val turn = smooth(u, .425f, .805f)
        val near = when (route) {
            Route.REVEAL -> minOf(306f, tw * 2.12f)
            Route.NEXT -> tw * 1.46f
            Route.REPLACE -> minOf(322f, tw * 1.38f)
        }
        // 固定焦距，模型不缩放。近景与远景共用同一个盘径。
        val depth = mix(DEPTH * tw / near * (1.12f - .12f * reach), DEPTH, away)
        val width = tw * DEPTH / depth
        val pitch = PITCH - (17f + 4f * reach) * (1f - smooth(u, .45f, .965f))
        val lift = width * (.145f + .042f * reach) * take * lower(-dt, duration)
        val x: Float
        val tableY: Float
        if (first) {
            // 笼口特写不跳起；横向反带一点，再把盘送进第一格。
            x = mix(180f + side * 15f * reach, tx, smooth(u, .475f, .985f))
            tableY = mix(h * .58f + 77f * reach, ty, smooth(u, .51f, .88f))
        } else if (route == Route.NEXT) {
            // 从本列的近侧转进来，先横过来再往远处推，绕开已经摆好的餐具。
            val edge = 180f - abs(tx - 180f) + .8f * near
            val reachY = (.8f * h - ty).coerceIn(tw * 1.27f, tw * 1.85f).coerceAtMost(duration * .29f)
            val center = tx == 180f
            val bend = if (center) .14f * smooth(u, .46f, .76f) else -.22f * reach + .36f * smooth(u, .52f, .77f)
            val cross = smooth(u, 0f, if (center) .61f else .52f)
            x = tx + side * (edge * (1f - cross) + tw * bend * (1f - smooth(u, .79f, .97f)))
            tableY = ty + reachY * (.65f + .35f * reach) * (1f - smooth(u, .465f, .89f))
        } else {
            // 换菜时前后排都可能有人：弧线收在本格，近端仍能读到盘面翻起。
            val edge = 180f - abs(tx - 180f) + .8f * near
            val arc = .09f * tw * reach * (1f - smooth(u, .42f, .71f))
            x = tx + side * (edge * (1f - smooth(u, 0f, .676f)) + arc)
            val reachY = (h - 125f - ty).coerceIn(.49f * tw, .59f * tw)
            tableY = ty + reachY * (.35f + .65f * reach) * (1f - smooth(u, .48f, .87f))
        }
        val wrist = smooth(u, .73f, .96f)
        val lead = runIn(dt)
        val slide = lead * smooth(u, .51f, .695f)
        val yaw = -2f - 8f * reach + 17f * turn
        val lag = (take - reach) * .005f - (turn - wrist) * .009f
        // 高杯在最紧的一排也只有 .80 个盘径的头部空间。手腕多往近侧带一点，
        // 仅改变放手前的桌面投影，不减小离桌高度或倾角，不改变接触点。
        val nearSide = (if (first) .52f else .40f) * lift * smooth(u, .54f, .78f) * smooth(-dt, 0f, 110f)
        return TrayPose(
            x + side * tw * SKID_X * slide, tableY + nearSide - lift + tw * SKID_Z * slide, width,
            pitch, side * mix(yaw, YAW * lead, wrist),
            side * (2.8f * reach - 5f * turn) * take * (1f - wrist),
            (-1.8f + 3.8f * reach - 3.1f * turn) * take * (1f - wrist),
            depth, lift, smooth(dt + duration, 0f, if (first) 72f else 36f), 0f,
            side * (lag - .004f * wrist), .006f * (turn - reach) - .003f * wrist
        )
    }

    // 末段放手，保持向下的速度直到触桌，不把盘子挂在桌面上空缓停。
    private fun lower(remaining: Float, duration: Float): Float {
        val t = (remaining / minOf(260f, .27f * duration)).coerceIn(0f, 1f)
        return t * (1f + t - t * t)
    }

    private const val SKID_X = .036f
    private const val SKID_Z = .018f
    private const val YAW = 2.3f
    private const val BRAKE = 155f

    // 在触桌前接上滑行的切线；触桌只卸掉竖向速度，桌面摩擦再消掉横向动量。
    private fun runIn(dt: Float) = 1f - (2f * dt / BRAKE) / (1f - dt / 52f)

    private fun settle(dt: Float, side: Float, tx: Float, ty: Float, tw: Float): TrayPose {
        if (dt >= 340f) return rest(tx, ty, tw)
        val coast = (1f - dt / BRAKE).coerceAtLeast(0f)
        val skid = coast * coast
        // 一侧先咬住，绕支点多转一点。食物的余动晚于盘沿消尽。
        val pivot = smooth(dt, 20f, 150f) - smooth(dt, 150f, 248f)
        val food = .004f + .01f * smooth(dt, 0f, 98f) - .018f * smooth(dt, 98f, 227f) +
            .004f * smooth(dt, 227f, 340f)
        return TrayPose(
            tx + side * tw * SKID_X * skid, ty + tw * SKID_Z * skid, tw,
            PITCH, side * (YAW * skid - .68f * pivot), 0f, 0f,
            DEPTH, 0f, 1f, smooth(dt, 0f, 335f), -side * food, -.75f * food
        )
    }

    private fun rest(x: Float, y: Float, w: Float) =
        TrayPose(x, y, w, PITCH, 0f, 0f, 0f, DEPTH, 0f, 1f, 1f)

    private fun smooth(v: Float, start: Float, end: Float): Float {
        val u = ((v - start) / (end - start)).coerceIn(0f, 1f)
        return u * u * (3f - 2f * u)
    }

    private fun mix(a: Float, b: Float, t: Float) = a + (b - a) * t
}
