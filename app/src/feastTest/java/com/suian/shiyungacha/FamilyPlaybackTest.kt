package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class FamilyPlaybackTest {
    @Test fun foldUnsealsAndLandsOnTheForegroundClockOnlyForTheFirstShow() {
        val dinner = familyScene(true, Meal.DINNER, true)
        val show = DeskShow(false, null, dinner)
        assertEquals(FamilyScene.FOLD, show.scene)
        assertTrue(show.playTrack)
        val fold = checkNotNull(show.scene)
        assertEquals(-10000f, show.elapsed(0), 0f)
        assertEquals(181, fold.index(show.elapsed(6066)))
        assertEquals(182, fold.index(show.elapsed(6067)))
        assertEquals(203, fold.index(show.elapsed(6767)))
        assertEquals(221, fold.index(show.elapsed(7367)))
        assertEquals(239, fold.index(show.elapsed(7967)))
        assertEquals(299, fold.index(show.elapsed(10000)))
        assertEquals(0f, show.elapsed(10000), 0f)
        for (meal in Meal.entries) {
            val short = DeskShow(true, null, familyScene(true, meal, true))
            assertFalse(short.playTrack)
            assertNull(short.scene)
            assertEquals(0f, short.elapsed(0), 0f)
        }
    }

    @Test fun backgroundCountsStopAtTheHandoffRatherThanTheEndOfTheTrack() {
        // 早晚餐各 10 秒 × 30；午餐 7.26 秒 × 60，最后一帧从 7.25 秒开始。
        for ((meal, frames) in listOf(
            Meal.LUNCH to 436, Meal.BREAKFAST to 300, Meal.DINNER to 300
        )) {
            val scene = checkNotNull(familyScene(true, meal, true))
            val samples = SceneSamples(scene)
            assertTrue(samples.include(0))
            assertTrue(samples.include(8, 10))
            assertFalse(samples.include(8, 13))
            assertEquals(14, samples.frames("cancel"))
            assertEquals(scene.folder, frames, samples.frames("complete"))
        }
    }

    @Test fun liveSceneReportsActualCanvasAndKeepsMotionClockSeparate() {
        val clock = FrameWindow(30)
        clock.frame(0L, true, 2_000_000L)
        val record = clock.stats(3).record(
            1, Quality.BALANCED, 720, 1600, "complete", 10_000, null, null,
            backgroundFrames = 300, meal = Meal.DINNER
        )
        assertTrue(record.contains("画布 720×1600"))
        assertTrue(record.contains("场景时标 30 帧/秒"))
        assertFalse(record.contains("片源"))
    }

    @Test fun eachNewMealUsesItsOwnMixOrStemAndRestoringNeverLoadsAScene() {
        for ((meal, dir) in listOf(
            Meal.BREAKFAST to "sparrow", Meal.LUNCH to "noon", Meal.DINNER to "fold"
        )) {
            val scene = checkNotNull(familyScene(true, meal, true))
            assertEquals(meal, scene.meal)
            assertEquals("$dir/mix.ogg", scene.sound(true, true))
            assertEquals("$dir/music.ogg", scene.sound(true, false))
            assertEquals("$dir/effects.ogg", scene.sound(false, true))
            assertNull(scene.sound(false, false))
            assertNull(familyScene(true, meal, false))
            assertNull(familyScene(false, meal, true))
        }
    }
}
