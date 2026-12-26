package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.hypot
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class FeastMotionTest {
    private fun plate(ms: Float, index: Int = 0, count: Int = 3) =
        FeastMotion.pose(ms, index, count, 180f, 450f, 285f,
            90f + 180f * (index % 2), 261f + 180f * (index / 2), 156f)

    @Test fun firstDishIsTossedCaughtAndLoadedBeforeLeavingTheSteamer() {
        assertEquals(FlightPose(180f, 450f, 285f, 0f, 0f, 0f, 0f, 0f), plate(-10f))
        val apex = plate(270f)
        assertEquals(370.2f, apex.y, .01f)
        assertEquals(1f, apex.alpha, 0f)
        assertTrue(apex.lift > .6f && apex.width > 285f)
        assertEquals(450f, plate(540f).y, .01f)
        assertEquals(0f, plate(540f).lift, 0f)
        assertTrue(plate(615f).y > 458f)
        assertTrue(plate(930f).y < 450f)
        val load = plate(1100f)
        assertTrue(load.x > 180f && load.y > 460f)
        assertEquals(0f, load.tilt, 0f)
        assertTrue(plate(1200f).width > load.width)
        val arc = plate(1430f)
        assertTrue(arc.x in 120f..150f && arc.y < 310f)
        assertTrue(arc.width in 170f..270f && arc.tilt in .3f..0.9f)
        assertEquals(1f, arc.lift, .001f)
        assertEquals(0f, arc.land, 0f)
    }

    @Test fun nextDishAppearsOnlyAfterTouchdownWhileTheNameDevelops() {
        assertEquals(4280f, FeastMotion.span(3), 0f)
        for (i in 0..2) {
            val contact = 1760f + i * 1050f
            val landing = plate(contact, i)
            val resting = plate(contact + 320f, i)
            assertTrue(hypot(landing.x - resting.x, landing.y - resting.y) in .3f..3f)
            assertEquals(0f, landing.lift, 0f)
            assertEquals(0f, landing.land, 0f)
            assertEquals(.5f, plate(contact + 160f, i).land, .001f)
            assertEquals(1f, resting.land, 0f)
            if (i < 2) {
                assertEquals(0f, plate(contact, i + 1).alpha, 0f)
                assertEquals(1f, plate(contact + 180f, i + 1).alpha, 0f)
            }
        }
    }

    @Test fun secondDishClearsTheFirstPlateOnItsWayToTheRight() {
        for (ms in 1760..2810 step 5) {
            val left = plate(ms.toFloat())
            val right = plate(ms.toFloat(), 1)
            val distance = hypot(right.x - left.x, (right.y - left.y) / .8f)
            assertTrue("ms=$ms", distance >= (left.width + right.width) / 2f)
        }
    }

    @Test fun poseIsContinuousAndNeverFadesOrFlipsMidFlight() {
        for (i in 0..2) {
            var prev = plate(0f, i)
            for (ms in 1..4280) {
                val p = plate(ms.toFloat(), i)
                assertTrue("ms=$ms plate=$i", hypot(p.x - prev.x, p.y - prev.y) < 1.5f)
                assertTrue(abs(p.width - prev.width) < 1f && abs(p.angle - prev.angle) < .1f)
                assertTrue(p.angle in -5f..5f && p.lift in 0f..1f)
                assertTrue(p.tilt in prev.tilt..1f && p.land in prev.land..1f)
                assertTrue(p.alpha in prev.alpha..1f)
                prev = p
            }
        }
    }

    @Test fun singleAndLongMealsSettleExactlyEvenOnSeekOrSkip() {
        assertEquals(0f, FeastMotion.span(0), 0f)
        assertThrows(IllegalArgumentException::class.java) { plate(0f, 3, 3) }
        assertTrue(FeastMotion.span(20) < 15000f)
        for (count in listOf(1, 2, 3, 4, 8, 20, 35)) {
            val end = FeastMotion.span(count)
            for (i in 0 until count) {
                val target = FlightPose(90f + 180f * (i % 2), 261f + 180f * (i / 2),
                    156f, 0f, 1f, 1f, 0f, 1f)
                assertEquals(target, plate(end, i, count))
                assertEquals(target, plate(end - 80f, i, count))
                assertEquals(target, plate(end + 5000f, i, count))
            }
            assertTrue(plate(end - 250f, count - 1, count).land in .1f..0.9f)
        }
    }
}
