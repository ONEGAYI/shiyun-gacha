package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SealMotionTest {
    @Test fun sourceClockReachesTheLastStrokeEvenWhenTheFamilyShotStopsAt471() {
        for ((source, expected) in listOf(
            0f to 500f, 420f to 500f, 423f to 505f, 426f to 510f,
            441f to 530.5f, 456f to 551f, 463.5f to 560.5f, 471f to 570f,
            482.5f to 579.5f, 494f to 589f, 527.5f to 636f, 561f to 683f, 600f to 683f
        )) {
            assertEquals("n=$source", expected, SealMotion.frame(source), .0001f)
        }
        for (n in 420 until 561) {
            assertTrue(SealMotion.frame(n.toFloat()) < SealMotion.frame(n + 1f))
        }
    }

    @Test fun brushAdvancesAcrossThePaperThenTheWholePrintBreathesThroughTheTail() {
        assertEquals(76.4f, SealMotion.front(504f), .0001f)
        assertEquals(393.2f, SealMotion.front(526f), .0001f)
        assertEquals(710f, SealMotion.front(548f), .0001f)
        assertEquals(0f, SealMotion.lift(504f), 0f)
        assertEquals(0f, SealMotion.lift(570f), 0f)
        assertEquals(-1.6f, SealMotion.lift(596f), .0001f)
        assertEquals(0f, SealMotion.lift(622f), .0001f)
        assertEquals(1.6f, SealMotion.lift(648f), .0001f)
        assertEquals(-.82774f, SealMotion.lift(683f), .0001f)
    }

    @Test fun fiveStampsStrikeLeftToRightThenCompressAndRebound() {
        assertEquals(listOf(
            Stamp(510, 169f, 231f, .73f, -.24f),
            Stamp(518, 254f, 206f, .86f, -.10f),
            Stamp(526, 347f, 188f, 1f, -.03f),
            Stamp(534, 441f, 173f, .86f, -.07f),
            Stamp(542, 524f, 157f, .73f, .09f)
        ), SealMotion.stamps)
        for (stamp in SealMotion.stamps) {
            val hit = stamp.beat.toFloat()
            assertEquals(stamp.size, SealMotion.starScale(683f, stamp), 0f)
            assertEquals(0f, SealMotion.starScale(hit - .25f, stamp), 0f)
            assertEquals(0f, SealMotion.starAlpha(hit - .25f, stamp), 0f)
            assertEquals(.15625f, SealMotion.starAlpha(hit, stamp), 0f)
            assertEquals(.84375f, SealMotion.starAlpha(hit + 2, stamp), 0f)
            assertEquals(1f, SealMotion.starAlpha(hit + 3, stamp), 0f)
            assertEquals(1.25f * stamp.size, SealMotion.starScale(hit, stamp), .0001f)
            assertEquals(1.2f * stamp.size, SealMotion.starScale(hit + 1, stamp), .0001f)
            assertEquals(.93f * stamp.size, SealMotion.starScale(hit + 4, stamp), .0001f)
            assertEquals(.965f * stamp.size, SealMotion.starScale(hit + 7, stamp), .0001f)
            assertEquals(stamp.size, SealMotion.starScale(hit + 10, stamp), 0f)
        }
    }

    @Test fun charactersFadeInFourFramesApartAndFinishMovingAfterTheyAreOpaque() {
        for ((i, start) in listOf(550f, 554f, 558f).withIndex()) {
            assertEquals(0f, SealMotion.letterAlpha(start, i), 0f)
            assertEquals(1f, SealMotion.letterOffset(start, i), 0f)
            assertEquals(.04296875f, SealMotion.letterAlpha(start + 1, i), 0f)
            assertEquals(.84375f, SealMotion.letterOffset(start + 3, i), 0f)
            assertEquals(.5f, SealMotion.letterAlpha(start + 4, i), 0f)
            assertEquals(1f, SealMotion.letterAlpha(start + 8, i), 0f)
            assertEquals(.259259f, SealMotion.letterOffset(start + 8, i), .0001f)
            assertEquals(0f, SealMotion.letterOffset(start + 12, i), 0f)
            assertEquals(1f, SealMotion.letterAlpha(683f, i), 0f)
            assertEquals(0f, SealMotion.letterOffset(683f, i), 0f)
            assertEquals(0f, SealMotion.letterAlpha(492f, i), 0f)
            assertEquals(1f, SealMotion.letterOffset(492f, i), 0f)
        }
    }
}
