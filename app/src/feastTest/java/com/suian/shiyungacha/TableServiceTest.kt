package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.hypot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class TableServiceTest {
    private val meals = listOf(1, 3, 4, 11)
    private data class Place(val x: Float, val y: Float, val w: Float)

    // 四份为 360 × 800 的两排；长墙用最小行距，含最后一格居中。
    private fun places(count: Int): List<Place> = when (count) {
        1 -> listOf(Place(180f, 419f, 234f))
        3 -> listOf(Place(180f, 269f, 197f), Place(93f, 534f, 151f), Place(267f, 534f, 151f))
        else -> List(count) { i ->
            val x = if (count % 2 == 1 && i == count - 1) 180f else if (i % 2 == 0) 93f else 267f
            if (count == 4) Place(x, 262f + 240f * (i / 2), 151f)
            else Place(x, 207f + 193f * (i / 2), 137f)
        }
    }

    @Test fun revealHasTimeToReadAndOnlyLaterBeatsTightenOnLongWalls() {
        assertEquals(0f, TableService.span(0), 0f)
        assertThrows(IllegalArgumentException::class.java) { TableService.hit(3, 3) }
        assertTrue(TableService.span(4) in 5000f..6000f)
        assertTrue(TableService.span(20) < 15000f)
        val first = TableService.hit(0, 1)
        assertTrue(first in 1700f..2100f)
        for (count in meals) {
            assertEquals(first, TableService.hit(0, count), 0f)
            for (index in 1 until count) {
                val gap = TableService.hit(index, count) - TableService.hit(index - 1, count)
                assertTrue(gap in (if (count <= 4) 950f else 580f)..1300f)
            }
            val afterLast = TableService.span(count) - TableService.hit(count - 1, count)
            assertTrue(afterLast in 380f..520f)
        }
    }

    @Test fun servingLiftsAndOffersTheFirstDishBeforeTurningTowardTheWall() {
        for (count in meals) for (h in listOf(640f, 800f, 820f)) {
            val p = places(count).first()
            fun first(ms: Float) = TableService.serve(ms, 0, count, p.x, p.y, p.w, h)
            val reveal = first(90f)
            val pickedUp = first(475f)
            val offered = first(970f)
            assertEquals(0f, first(-1f).opacity, 0f)
            assertEquals(1f, reveal.opacity, 0f)
            assertTrue(reveal.x in 160f..200f && reveal.y in h * .5f..h * .64f)
            assertTrue(pickedUp.lift > 24f && pickedUp.y < reveal.y - 18f)
            assertTrue(offered.y > pickedUp.y + 35f && offered.lift > 20f)
            assertTrue(offered.width in 263f..323f && offered.width > reveal.width * 1.06f)
            assertTrue(offered.depth < reveal.depth && offered.pitch in 16f..25f)
            assertTrue(abs(offered.yaw - first(1480f).yaw) > 8f)
        }
    }

    @Test fun compactRowsAllowRoomForTheTallCupAboveTheRaisedFoot() {
        // 360×640 首排原始短屏位置。实模酸奶静止时杯顶已在盘足上方约 .70w，
        // 给俯角变化和杯缘留余量，临近餐位的盘足最多再往上走 .08w。
        for (i in 0..3) {
            val x = if (i % 2 == 0) 93f else 267f
            val y = 212.6f + (i / 2) * 210f
            val w = 145f
            val hit = TableService.hit(i, 4)
            fun checkRoom(p: TrayPose) {
                if (p.x in 0f..360f) check(y - p.y <= w * .08f) { "紧凑行上探 i=$i $p" }
            }
            for (ms in 0..360) checkRoom(TableService.serve(hit - ms, i, 4, x, y, w, 640f))
            for (ms in 0..TableService.exchangeMs.toInt()) {
                checkRoom(TableService.exchange(ms.toFloat(), true, x, y, w, 640f))
                checkRoom(TableService.exchange(ms.toFloat(), false, x, y, w, 640f))
            }
            val picked = TableService.exchange(200f, true, x, y, w, 640f)
            assertTrue(picked.lift > w * .14f && picked.y < y - w * .025f)
        }
    }

    private fun checkStep(prev: TrayPose, p: TrayPose, target: Place) {
        check(hypot(p.x - prev.x, p.y - prev.y) < 1.65f) { "过快 $prev -> $p" }
        check(abs(p.width - prev.width) < .85f && abs(p.lift - prev.lift) < .7f)
        check(abs(p.yaw - prev.yaw) < .16f && abs(p.pitch - prev.pitch) < .14f)
        check(abs(p.roll - prev.roll) < .08f && abs(p.tip - prev.tip) < .08f)
        check(abs(p.opacity - prev.opacity) < .06f && abs(p.land - prev.land) < .03f)
        check(hypot(p.lagX - prev.lagX, p.lagZ - prev.lagZ) < .0005f)
        check(p.lift in 0f..p.width * .25f && p.opacity in 0f..1f && p.land in 0f..1f)
        check(p.pitch in 15f..45f && p.depth in 1.64f..4f)
        check(abs(p.depth * p.width - target.w * 3.6f) < .01f)
        check(hypot(p.lagX, p.lagZ) <= .022f)
        // 连最外缘都留出倾角对应的高度，不用盘底穿桌来做回弹。
        val tilt = hypot(p.roll, p.tip)
        check(tilt <= 5f && p.lift >= p.width * tilt * .00873f) { "盘沿入桌 $p" }
    }

    private fun checkLanding(target: Place, hit: Float, at: (Float) -> TrayPose) {
        val touch = at(hit)
        val stop = at(hit + 265f)
        val late = at(hit + 350f)
        fun distance(p: TrayPose) = hypot(p.x - target.x, p.y - target.y)
        assertTrue(at(hit - 130f).lift > target.w * .06f && at(hit - 1f).lift > 0f)
        assertTrue(at(hit - 90f).y < touch.y - 3f)
        assertTrue(touch.lift == 0f && touch.land == 0f && touch.opacity == 1f)
        assertTrue(distance(touch) in target.w * .025f..target.w * .06f)
        val before = touch.x - at(hit - 1f).x
        val after = at(hit + 1f).x - touch.x
        assertTrue(abs(before) > .025f && before * after > 0f && abs(before - after) < .01f)
        // 放手和滑停必须沿同一方向，中间不可先退一下再继续。
        var lastX = at(hit - 130f).x
        for (dt in -129..160) {
            val x = at(hit + dt).x
            check((x - lastX) * after >= 0f) { "落桌前后反向 dt=$dt $target" }
            lastX = x
        }
        assertTrue(distance(at(hit + 60f)) in .5f..distance(touch) * .7f)
        assertTrue(abs(touch.yaw) > 1f && touch.yaw * at(hit + 160f).yaw < 0f)
        assertTrue(stop.yaw == 0f && distance(stop) == 0f)
        assertTrue(hypot(stop.lagX, stop.lagZ) > .001f)
        assertTrue(late.lagX == 0f && late.lagZ == 0f && late.land == 1f)
        assertTrue(late.pitch in 38f..45f && late.depth in 3f..4f)
        assertEquals(target.w, late.width, 0f)
    }

    @Test fun everyPlateKeepsItsDepthAndMomentumThroughContactAndEndsAtTheSkipPose() {
        for (count in meals) {
            val wall = places(count)
            for ((i, target) in wall.withIndex()) {
                fun sample(ms: Float) = TableService.serve(ms, i, count, target.x, target.y, target.w, 800f)
                val start = if (i == 0) 0f else TableService.hit(i - 1, count)
                val hit = TableService.hit(i, count)
                val end = TableService.span(count)
                assertEquals(0f, sample(start).opacity, 0f)
                var prev = sample(-1f)
                var nearest = Float.MAX_VALUE
                var lowest = Float.MAX_VALUE
                var nearFramesMs = 0
                for (ms in 0..end.toInt()) {
                    val p = sample(ms.toFloat())
                    checkStep(prev, p, target)
                    check(p.land >= prev.land && p.opacity >= prev.opacity)
                    if (ms < hit) check(p.land == 0f)
                    if (ms >= hit) check(p.lift == 0f)
                    if (ms > 90 && p.opacity < 1f) check(abs(p.x - 180f) > 180f + p.width * .64f)
                    if (p.x in 0f..360f && p.opacity == 1f) {
                        nearest = minOf(nearest, p.depth)
                        lowest = minOf(lowest, p.pitch)
                        if (abs(p.x - 180f) + p.width * .50f < 180f && p.pitch < 25f) nearFramesMs++
                    }
                    for (j in 0 until i) checkClear(p, wall[j])
                    prev = p
                }
                checkLanding(target, hit, ::sample)
                assertTrue("近景必须能看到全盘 count=$count i=$i", nearFramesMs >= 65)
                assertTrue(prev.depth - nearest > .65f && prev.pitch - lowest in 15f..25f)
                assertEquals(prev, sample(hit + 350f))
                assertEquals(prev, sample(end + 10000f))
            }
        }
    }

    // 按盘缘椭圆而非中心点判断；加上透视放大的外余量。
    private fun checkClear(p: TrayPose, other: Place) {
        val gap = hypot(p.x - other.x, (p.y - other.y) / .8f) - .525f * (p.width + other.w)
        check(gap >= 0f) { "与相邻格碰撞 $gap: $other $p" }
    }

    @Test fun exchangeCarriesTheOldDishOutIntactBeforeDippingTheNewOneIntoTheVacancy() {
        val end = TableService.exchangeMs
        assertTrue(end in 1300f..1700f)
        for (count in meals) for (h in listOf(640f, 800f, 820f)) {
            val wall = places(count)
            for ((i, target) in wall.withIndex()) {
                // 将长墙的每一格轮流滚到可见区域，包括标题和底栏附近。
                val y = target.y.coerceIn(163f, h - 186f)
                val p = target.copy(y = y)
                fun old(t: Float) = TableService.exchange(t, true, p.x, p.y, p.w, h)
                fun fresh(t: Float) = TableService.exchange(t, false, p.x, p.y, p.w, h)
                val rest = TableService.serve(TableService.span(count), i, count, p.x, p.y, p.w, h)
                assertEquals(rest, old(-5f))
                assertEquals(rest, old(0f))
                assertEquals(rest, fresh(end))
                assertEquals(rest, fresh(end + 500f))
                assertTrue(old(165f).lift > p.w * .08f && abs(old(165f).x - p.x) < p.w * .09f)
                var a = old(0f)
                var b = fresh(0f)
                var hit = -1f
                var forward = 0f
                var lowest = 90f
                var closest = 4f
                var framed = 0
                val others = wall.filter { it != target }.map { it.copy(y = it.y - target.y + y) }
                for (ms in 1..end.toInt()) {
                    val out = old(ms.toFloat())
                    val inc = fresh(ms.toFloat())
                    checkStep(a, out, p)
                    checkStep(b, inc, p)
                    check(out.opacity <= a.opacity && inc.opacity >= b.opacity)
                    check(out.land <= a.land && inc.land >= b.land)
                    check(out.opacity * inc.opacity == 0f)
                    check(out.width >= p.w - .001f)
                    for (tray in listOf(out, inc)) {
                        if (tray.opacity < 1f) check(abs(tray.x - 180f) > 180f + tray.width * .64f)
                        for (other in others) checkClear(tray, other)
                    }
                    if (inc.x in 0f..360f) {
                        if (abs(inc.x - 180f) + inc.width * .50f < 180f && inc.lift > 0f) framed++
                        forward = maxOf(forward, inc.y - p.y)
                        lowest = minOf(lowest, inc.pitch)
                        closest = minOf(closest, inc.depth)
                    }
                    if (inc.lift == 0f && b.lift > 0f) hit = ms.toFloat()
                    a = out
                    b = inc
                }
                assertTrue(a.opacity == 0f && forward >= .16f * p.w)
                assertTrue("新盘须完整入画再落桌 count=$count i=$i", framed >= 205)
                assertTrue(rest.pitch - lowest in 15f..25f && rest.depth - closest > .65f)
                assertTrue(hit in 1000f..end - 310f)
                checkLanding(p, hit, ::fresh)
            }
        }
    }
}
