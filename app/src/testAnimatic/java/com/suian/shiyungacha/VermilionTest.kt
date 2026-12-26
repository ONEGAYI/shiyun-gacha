package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class VermilionTest {
    @Test fun plateAndProofUseTheOriginalTakeNotTheMaterialClock() {
        val cues = File("../tools/triptych/take1.csv").readText()
        val clock = BoardTiming(cues, BoardChoice.MORNING)
        for (take in clock.scene.dishes) {
            assertTrue(SealCue.matches(take.title, take.ink != null))
            for (f in 0..clock.last) {
                val source = clock.source(f.toFloat())
                val frame = clock.sealFrame(f)
                assertEquals("take=$take", f.toFloat(), SealCue.sample(source, frame), 0f)
                assertEquals(f >= 504, SealCue.visible(source, frame))
            }
        }
        val classic=BoardTiming(File("../tools/animatic/timing.csv").readText())
        assertNull(classic.sealFrame(510))
        assertEquals(570f, SealCue.sample(471f, null), 0f)
        assertTrue(SealCue.visible(471f, null))
    }

    @Test fun onlyUseSharedSealsWithTheMatchingLetterBlocks() {
        assertTrue(SealCue.matches("茶叶蛋", false))
        assertFalse(SealCue.matches("茶叶蛋", true))
        for (dish in listOf("鲜肉包", "水蒸蛋")) {
            assertTrue(dish, SealCue.matches(dish, true))
            // 家庭奖池里同名的自定义菜没有固定字版。
            assertFalse(SealCue.matches(dish, false))
        }
        for (dish in listOf("茶叶蛋配粥", "小笼包")) {
            assertFalse(SealCue.matches(dish, false))
            assertFalse(SealCue.matches(dish, true))
        }
    }

    @Test fun brushFitsFullAndShortPortraitSizesAndMatchesTheCut() {
        assertEquals(1f,SealCue.scale(720f,528f),0f)
        assertEquals(1f,SealCue.scale(720f,1600f),0f)
        for ((w,h) in listOf(720f to 422f, 720f to 528f, 390f to 278f, 1260f to 924f)) {
            val s=SealCue.scale(w,h)
            assertTrue(s>0f && 460f*s<=h+0.01f && 610f*s<w)
        }
    }
}
