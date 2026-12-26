package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class VermilionTest {
    @Test fun plateAndProofUseTheOriginalTakeNotTheMaterialClock() {
        val first = BoardTiming(File("../tools/triptych/take1.csv").readText(), BoardChoice.select(true, 1))
        for (f in 0..first.last) {
            val source = first.source(f.toFloat())
            assertEquals(f.toFloat(), SealCue.sample(source, first.sealFrame(f)), 0f)
            if (f == 504) {
                assertTrue(source < 423f)
                assertTrue(SealCue.visible(source, first.sealFrame(f)))
            }
            if (f <= 503) assertFalse(SealCue.visible(source, first.sealFrame(f)))
        }
        val two = BoardTiming(File("../tools/triptych/take2.csv").readText(), BoardChoice.select(true, 2))
        assertNull(two.sealFrame(527))
        val classic=BoardTiming(File("../tools/animatic/timing.csv").readText())
        assertNull(classic.sealFrame(510))
        assertEquals(570f, SealCue.sample(471f, null), 0f)
        assertTrue(SealCue.visible(471f, null))
    }

    @Test fun onlyUseTheHandDrawnTitleWhereItBelongs() {
        assertTrue(SealCue.matches("茶叶蛋", false))
        assertFalse(SealCue.matches("茶叶蛋", true))
        for (dish in listOf("鲜肉包","水蒸蛋","茶叶蛋配粥","小笼包"))
            assertFalse(SealCue.matches(dish, false))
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
