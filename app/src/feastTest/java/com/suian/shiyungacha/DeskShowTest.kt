package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class DeskShowTest {
    @Test fun releasesAreNumberedPerMeal() {
        assertEquals(listOf("1.0", "1.0", "1.0"), FamilyScene.entries.map { it.version })
        assertEquals(3, FamilyScene.entries.map { it.folder }.distinct().size)
    }

    @Test fun waitForTheActualAudioOriginThenCoastPastTheEndOfTheTrack() {
        for ((scene, delay) in listOf(
            FamilyScene.NOON to 88L, FamilyScene.SPARROW to 169L, FamilyScene.FOLD to 202L,
            FamilyScene.NOON to 0L, FamilyScene.FOLD to 411L
        )) {
            val show = DeskShow(false, null, scene)
            val end = if (scene == FamilyScene.NOON) 9600 else 10000
            var reads = 0
            show.align(0L, 0, end)
            fun at(t: Long) = show.tick(t) {
                reads++
                (t - delay).coerceIn(0L, end.toLong()).toInt()
            }
            var previous = 0L
            for (t in 0L..700L step 8L) {
                val f = at(t)
                assertTrue(f >= previous)
                if (t <= delay) assertEquals(0L, f)
                previous = f
            }
            assertFalse(show.aligning)
            assertTrue(reads in 1..24)
            val anchored = reads
            assertEquals(0f, show.elapsed(at(scene.revealMs + delay)), 0f)
            assertEquals(end.toLong(), at(end + delay))
            assertEquals(12340L, at(12340L + delay))
            assertEquals(anchored, reads)
        }
    }

    @Test fun resumeReanchorsEvenIfAudioDrainedWhilePausedAndEarlyReadingsJumpBack() {
        val show = DeskShow(false, null, FamilyScene.FOLD)
        show.align(0, 0, 10000)
        assertEquals(100L, show.tick(242) { 100 })
        assertEquals(2732L, show.tick(2874) { fail(); -1 })
        // one-swap.log：暂停时为 2732 ms，回到前台时媒体已排空到 2833 ms。
        show.align(2876, 2833, 10000)
        assertEquals(2833L, show.tick(2910) { 2700 })
        assertEquals(2833L, show.tick(2970) { 2833 })
        assertEquals(2940L, show.tick(3062) { 2940 })
        assertFalse(show.aligning)
        assertEquals(5610L, show.tick(5732) { fail(); -1 })
        show.align(10102, 9980, 10000)
        assertEquals(10000L, show.tick(10152) { 10000 })
        assertFalse(show.aligning)
        assertEquals(12340L, show.tick(12492) { fail(); -1 })
    }

    @Test fun missingClockCannotStallAndWithoutAFamilyTrackWeNeverPoll() {
        val show = DeskShow(false, null, FamilyScene.NOON)
        show.align(0, 0, 9600)
        var polls = 0
        for (t in 0L..1500L) show.tick(t) { polls++; 0 }
        assertFalse(show.aligning)
        assertTrue(polls in 1..25)
        assertTrue(show.tick(1600) { fail(); -1 } > 0)
        for (other in listOf(DeskShow(false, null, FamilyScene.FOLD), DeskShow(true, null, FamilyScene.FOLD),
            DeskShow(false, null, null), DeskShow(true, 443, null))) {
            if (other.scene == null) other.align(0L, 0, 10000)
            assertEquals(207L, other.tick(207L) { fail(); -1 })
            assertFalse(other.aligning)
        }
    }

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
