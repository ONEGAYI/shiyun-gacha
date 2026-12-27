package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MealQualityTest {
    @Test fun onlyACompletedFullRateFilmInformsTheNextAutoSelection() {
        val q = MealQuality()
        assertEquals(Quality.BALANCED, q.choose(Quality.AUTO, false))
        assertEquals(Quality.SAVER, q.choose(Quality.AUTO, true))
        assertEquals(Quality.FINE, q.choose(Quality.FINE, true))
        q.finish(60, "skip", 31_000_000L)
        assertEquals(Quality.BALANCED, q.choose(Quality.AUTO, false))
        q.finish(60, "complete", 31_000_000L)
        q.finish(30, "complete", 16_000_000L)
        assertEquals(Quality.SAVER, q.choose(Quality.AUTO, false))
        q.finish(60, "complete", 16_000_000L)
        assertEquals(Quality.BALANCED, q.choose(Quality.AUTO, false))
    }

    @Test fun lowerRenderRateNeverSlowsTheSixtyFpsAnimationClock() {
        val q = MealQuality()
        val low = dimensions(1080, 2400, q.choose(Quality.SAVER, false))
        val high = dimensions(1080, 2400, q.choose(Quality.FINE, false))
        assertEquals(0, q.frame(1, low))
        assertEquals(430, q.frame(431, low))
        assertEquals(432, q.frame(432, low))
        assertEquals(431, q.frame(431, high))
        assertEquals(573, q.frame(573, low))
    }
}
