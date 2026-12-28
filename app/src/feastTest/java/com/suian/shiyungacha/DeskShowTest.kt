package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class DeskShowTest {
    @Test fun morningUsesIndependentStemsWithoutSubstitutingTheFullMix() {
        val original = "triptych/t1.ogg"
        assertEquals(original, morningTrack(original, true, true))
        assertEquals("triptych/music.ogg", morningTrack(original, true, false))
        assertEquals("triptych/effects.ogg", morningTrack(original, false, true))
        assertNull(morningTrack(original, false, false))
    }

    @Test fun interruptedLunchContinuesAndRedrawGoesStraightToThePlates() {
        val full = DeskShow(short = false, morningFrame = null, family = FamilyScene.NOON)
        var wallTime = 10_000L
        val clock = DeskClock { wallTime }
        val start = clock.now()
        fun elapsed() = full.elapsed(clock.now() - start)
        assertEquals(-7260f, elapsed(), .01f)
        wallTime += 4300
        clock.pause()
        wallTime += 90_000
        assertEquals(-2960f, elapsed(), .01f)
        clock.resume()
        wallTime += 2960
        assertEquals(0f, elapsed(), .01f)
        wallTime += 2340
        assertEquals(2340f, elapsed(), .01f)
        assertEquals(FamilyScene.NOON, full.scene)
        val redraw = DeskShow(short = true, morningFrame = null, family = FamilyScene.NOON)
        assertNull(redraw.scene)
        assertEquals(0f, redraw.elapsed(0L), .01f)
        assertFalse(redraw.playTrack)
        val morning = DeskShow(short = true, morningFrame = 443, family = null)
        assertTrue(morning.playTrack)
        assertEquals(431, morning.firstFrame)
        assertEquals(0f, morning.elapsed(200L), .01f)
    }
}
