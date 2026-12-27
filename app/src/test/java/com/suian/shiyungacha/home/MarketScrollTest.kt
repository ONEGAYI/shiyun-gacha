package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MarketScrollTest {
    @Test fun halfPullReturnsButAFlickChangesPage() {
        val start = MarketScroll(1).grab()
        val half = start.drag(.5f, 2)
        assertEquals(1.5f, half.position, .00001f)
        assertEquals(1, half.release(.1f, 2).glide!!.page)
        for (direction in listOf(-1, 1)) {
            val far = start.drag(direction * .56f, 2)
            val short = start.drag(direction * .08f, 2)
            assertEquals(1 + direction, far.release(0f, 2).glide!!.page)
            assertEquals(1 + direction, short.release(direction * 1.3f, 2).glide!!.page)
            assertEquals(1, far.release(direction * -2f, 2).glide!!.page)
        }
    }

    @Test fun edgesResistAndReboundWithoutJumping() {
        for (edge in listOf(0, 2)) {
            val sign = if (edge == 0) -1f else 1f
            val pull = MarketScroll(edge).grab().drag(.8f * sign, 2)
            val offset = (pull.position - edge) * sign
            assertTrue(offset > 0f && offset < .10f)
            assertEquals(edge.toFloat(), pull.drag(-.8f * sign, 2).position, .00001f)
            val rebound = pull.release(5f * sign, 2)
            assertEquals(edge, rebound.glide!!.page)
            val halfway = rebound.at(.5f)
            assertEquals(halfway.position, halfway.grab().drag(0f, 2).position, .00001f)
            assertTrue(rebound.at(1f).ready(edge))
        }
    }

    @Test fun canInterruptAndReverseWithoutActingOnOldPool() {
        val drag = MarketScroll(0).grab()
        val moving = drag.drag(.3f, 2).release(1.8f, 2)
        val partial = moving.at(.33f)
        val taken = partial.grab()
        assertEquals(partial.position, taken.position, 0f)
        assertNull(taken.glide)
        val returning = taken.drag(-.3f, 2).release(-1.4f, 2)
        for (s in listOf(drag, moving, partial, taken, returning)) {
            assertFalse(s.ready(0))
            assertFalse(s.ready(1))
        }
        assertTrue(returning.at(1f).ready(0))
        assertFalse(moving.at(1f).ready(0))
        assertTrue(moving.at(1f).ready(1))
    }

    @Test fun directChoicePassesThroughNeighborsEvenWithRepeatedScenes() {
        val existing = MenuBook.decode("0\tAUTO\nBREAKFAST\t早餐\nLUNCH\t午餐\nDINNER\t晚餐")
        val book = existing.save(existing.pools.size, Pool(Meal.DINNER, "夜宵", listOf("香菇粥")))
        val move = MarketScroll(0).select(book.page)
        assertEquals(0f, move.position, 0f)
        val samples = (0..100).map { move.at(it / 100f).position }
        assertTrue(samples.zipWithNext().all { (a, b) -> b >= a && b - a < .065f })
        assertTrue(move.at(1f).ready(3))
        assertTrue(MarketScroll(3).select(3).ready(3))
        assertEquals("香菇粥", Round().start(book, null, 1).draw!!.dish)
    }

    @Test fun carriesVelocityThenComesToRestAndStops() {
        val pull = MarketScroll(0).grab().drag(.58f, 2)
        val fast = pull.release(2f, 2)
        val slow = pull.release(0f, 2)
        val glide = fast.glide!!
        assertTrue(glide.millis < slow.glide!!.millis)
        val dt = glide.millis * .001f / 1000
        assertEquals(2f, (fast.at(.001f).position - fast.position) / dt, .05f)
        assertEquals(1f, fast.at(.99f).position, .00001f)
        assertNull(fast.at(1f).glide)
    }

    @Test fun interruptionsCanContinueInEitherDirectionAcrossManyPools() {
        val moving = MarketScroll(8).select(0)
        for (fraction in 1..99) {
            val partial = moving.at(fraction * .01f)
            val held = partial.grab()
            assertEquals(partial.position, held.position, 0f)
            for (sign in listOf(1, -1)) {
                val release = held.drag(.32f * sign, 8).release(6f * sign, 8)
                val end = release.at(1f)
                assertTrue(end.ready(end.position.toInt()))
                assertTrue(end.position in 0f..8f)
                val low = minOf(release.position, end.position) - .00001f
                val high = maxOf(release.position, end.position) + .00001f
                for (frame in 0..30) {
                    assertTrue(release.at(frame / 30f).position in low..high)
                }
            }
        }
    }

    @Test fun staleResultCannotDismissANewDrawOrCancelPlayback() {
        val book = MenuBook().save(0, Pool(Meal.BREAKFAST, "早点", listOf("烧卖")))
        val first = Round().start(book, null, 1)
        assertTrue(first.playing)
        assertEquals(first, first.dismiss(1))
        val revealed = first.finish(1)
        assertEquals(Round(), revealed.dismiss(1))
        val next = revealed.start(book, 1, 2).finish(2)
        assertEquals(2L, next.draw!!.id)
        assertEquals(next, next.dismiss(1))
    }
}
