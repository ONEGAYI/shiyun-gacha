package com.suian.shiyungacha

import kotlin.math.abs
import org.junit.Assert.*
import org.junit.Test

class FeastInkTest {
    @Test fun fiveStarsFollowTheBrushAndStayInsideTheQuarterHeightSeal() {
        with(FeastInkMotion) {
            assertEquals(5, stars)
            for (i in 0 until stars) {
                val x = starX(i)
                assertTrue(abs(x) + radius <= 500f)
                assertTrue(abs(starY(i)) + radius <= 125f)
                if (i > 0) assertTrue(x - starX(i - 1) > radius * 2)
                assertEquals(0f, starScale(i, 0f), 0f)
                assertEquals(1f, starScale(i, 1f), 0f)
                for (frame in 1..100) {
                    val t = frame / 100f
                    val size = starScale(i, t)
                    assertTrue(size in starScale(i, (frame - 1) / 100f)..1f)
                    if (size > 0f) assertTrue(brushTip(t) >= x + radius * size)
                }
            }
        }
    }

    @Test fun landingSpreadsWithoutReboundAndFadesOut() {
        with(FeastInkMotion) {
            assertTrue(waveRadius(0f) < waveRadius(1f))
            assertTrue(waveAlpha(.2f) > .5f)
            for (frame in 1..100) {
                val t = frame / 100f
                assertTrue(waveRadius(t) >= waveRadius((frame - 1) / 100f))
                assertTrue(waveAlpha(t) in 0f..1f)
            }
            assertEquals(0f, waveAlpha(1f), 0f)
        }
    }
}
