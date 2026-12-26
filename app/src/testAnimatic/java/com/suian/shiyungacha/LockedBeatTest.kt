package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class LockedBeatTest {
    private val duration = 11_400_000_000L

    private fun warmed(periodNs: Long): LockedBeat {
        val clock = LockedBeat(683)
        clock.reset(0)
        repeat(6) { clock.warm(436_416_974_956_064L + it * periodNs) }
        return clock
    }

    @Test fun vivoFirstRunSwitchesFrom120To60WithoutInteriorHolds() {
        // direct-c/r1：最初 36 个快拍，之后切为慢拍。片头、片尾都计入 11.4 秒。
        val half = 8_291_328L
        val full = 16_582_656L
        val clock = warmed(half)
        val frames = (0..706).map { tick ->
            val t = minOf(tick, 36) * half + maxOf(0, tick - 36) * full
            clock.advance(t)
        }
        assertEquals(0, frames[4])
        assertEquals(1, frames[5]) // 快屏起幅留三个半拍，优先消化切频时的半拍偏移。
        assertEquals(1, frames[6])
        assertEquals(16, frames[36])
        assertEquals((16..683).toList(), frames.subList(36, 704))
        assertEquals(false, clock.finished(duration - 1))
        assertEquals(true, clock.finished(duration))
    }

    @Test fun fastPanelKeepsEveryFrameAndSplitsExcessAtTheEnds() {
        for (hz in listOf(60, 120)) for (ppm in 0..6500 step 100) {
            val period = 1e9 / (hz * (1 + ppm / 1e6))
            val clock = warmed(period.toLong())
            val stride = hz / 60
            var frame = -1
            var previousTick = 0
            var tick = 0
            while ((tick * period).toLong() < duration) {
                val t = (tick * period).toLong()
                val next = clock.advance(t)
                if (frame != next) {
                    assertEquals(frame + 1, next)
                    if (next >= 2) assertEquals(stride, tick - previousTick)
                    val error = t - next * 1e9 / 60
                    assertTrue("hz=$hz ppm=$ppm f=$next error=$error", kotlin.math.abs(error) < 42e6)
                    frame = next
                    previousTick = tick
                }
                tick++
            }
            assertEquals(683, frame)
        }
    }

    @Test fun slowAndNonIntegralRefreshUseAbsoluteTimeRatherThanStretchingAudio() {
        for (hz in listOf(119.22, 90.0, 59.61, 45.0, 30.0, 24.0)) {
            val period = 1e9 / hz
            val clock = warmed(period.toLong())
            val expected = BeatPacer(683)
            for (i in 0..(11.4 * hz).toInt()) {
                val t = (period * i).toLong()
                assertEquals("hz=$hz tick=$i", expected.advance(t), clock.advance(t))
            }
            assertEquals(true, clock.finished(duration))
            assertEquals(683, clock.advance(duration))
        }
    }

    @Test fun initialDoubleBeatIsAbsorbedButMidFilmStallDoesNotQueueOldFrames() {
        val clock = warmed(16_580_000)
        // direct-a/r2 起步少了一次回调，仍有机会交出 F1。
        assertEquals(0, clock.advance(0))
        assertEquals(0, clock.advance(33_160_828))
        assertEquals(1, clock.advance(49_739_642))
        assertEquals(2, clock.advance(66_318_970))
        assertEquals(240, clock.advance(4_000_000_000))
        assertEquals(240, clock.advance(3_999_999_999))
        assertEquals(241, clock.advance(4_016_666_666))
        assertEquals(683, clock.advance(Long.MAX_VALUE))
    }

    @Test fun replayAndResumeClearLockAndUseRemainingDuration() {
        val clock = warmed(16_582_000)
        assertEquals(0, clock.advance(16_582_000))
        clock.reset(492)
        assertEquals(492, clock.advance(0))
        assertEquals(493, clock.advance(16_666_666))
        assertEquals(false, clock.finished(3_199_999_999))
        assertEquals(true, clock.finished(3_200_000_000))
        assertEquals(683, clock.advance(3_200_000_000))
        clock.reset()
        assertEquals(0, clock.advance(0))
        assertEquals(1, clock.advance(16_666_666))
    }

    @Test fun warmOutlierAndPhaseNoiseDoNotDisturbTheLock() {
        val clock = LockedBeat(683)
        val step = 16_582_000L
        for (i in listOf(0, 1, 2, 4, 5, 6)) clock.warm(i * step)
        for (i in 0..687) {
            val jitter = if (i == 0) 0 else if (i % 2 == 0) 100_000 else -100_000
            assertEquals((i - 2).coerceIn(0, 683), clock.advance(i * step + jitter))
        }
    }

    @Test fun switchingTo90HzReleasesTheLockWithoutRewinding() {
        val clock = warmed(16_582_000)
        val start = 600 * 16_582_000L
        var f = 0
        for (i in 0..600) f = clock.advance(i * 16_582_000L)
        assertEquals(598, f)
        repeat(120) { i ->
            val t = start + (i + 1) * 1_000_000_000L / 90
            val next = clock.advance(t)
            assertTrue(next >= f)
            if (i > 3) assertTrue(kotlin.math.abs(t - next * 1e9 / 60) < 17e6)
            f = next
        }
    }

    @Test fun fastWarmupCannotBorrowTwoFramesFromAnExact60HzFilm() {
        val clock = warmed(8_291_000)
        for (i in 0..683) {
            assertEquals(i, clock.advance(i * 1_000_000_000L / 60))
        }
    }

    @Test fun oddHalfBeatSwitchSpendsOnlyTheUnavoidableLongInterval() {
        // sync-a/r1：33 个半拍后先到 35，再跨三个半拍到 38，随后是稳定的整拍。
        val clock = warmed(8_291_456)
        val ticks = (0..33).map { it * 8_291_200L } +
            listOf(290_194_816L, 315_068_160L, 331_651_072L, 348_233_600L)
        val changes = ticks.map { it to clock.advance(it) }.distinctBy { it.second }
        assertEquals((0..19).toList(), changes.map { it.second })
        val gaps = changes.drop(1).zipWithNext { a, b -> b.first - a.first }
        assertEquals(listOf(24_873_344L), gaps.filter { it > 18_000_000L })
        assertTrue(changes.all { (t, f) -> kotlin.math.abs(t - f * 1e9 / 60) < 42e6 })
    }

    @Test fun doubleBeatWhileStillOnTheFirstFrameDoesNotDiscardTheOpening() {
        // sync-a/r2：第二次回调才出现约 34.2 ms 的间隔，之后回摆至 15.54 ms。
        val clock = warmed(16_581_120)
        val ticks = listOf(0L, 16_579_452L, 50_804_841L, 66_348_708L, 82_928_420L, 99_508_004L)
        assertEquals(listOf(0, 0, 1, 2, 3, 4), ticks.map(clock::advance))
    }

    @Test fun switchOnEitherParityCanUseTailSlackWithoutCrossingTwoFrames() {
        // beat-a/r1 与 beat-b/r1：偶数个半拍，可能先经历一次整拍，再跨三个半拍。
        for (half in listOf(8_289_000L, 8_291_600L, 8_294_000L)) {
            for (cut in 6..89) for (bridge in 0..1) {
                val clock = warmed(half)
                val pivot = cut + 2 * bridge
                val times = (0..cut).toMutableList()
                if (bridge == 1) times.add(pivot)
                times.addAll(pivot + 3..1378 step 2)
                val changes = times.map { it * half }.takeWhile { it < duration }
                    .map { it to clock.advance(it) }.distinctBy { it.second }
                assertEquals("half=$half cut=$cut bridge=$bridge", 684, changes.size)
                assertTrue(changes.withIndex().all { (f, sample) ->
                    sample.second == f && kotlin.math.abs(sample.first - f * 1e9 / 60) < 42e6
                })
                assertTrue(changes.last().first + half * 2 <= duration)
            }
        }
    }

    @Test fun lateFirstSampleAndReboundDoNotCancelTheFastWarmup() {
        // beat-a/r4：首拍延迟，第二拍回摆。一个偏晚的回调不是降频证据。
        val clock = warmed(16_582_784)
        val ticks = listOf(0L, 17_736_025L, 33_064_792L, 49_634_908L, 66_216_412L)
        assertEquals(listOf(0, 0, 0, 1, 2), ticks.map(clock::advance))
    }

    @Test fun newRefreshModeNear60NeedsNoPaddingButAnIsolatedLateTickDoes() {
        for (offset in listOf(-15_000, 0, 15_000)) {
            val first = 16_666_667L + offset
            val changed = warmed(8_291_000L)
            assertEquals(1, changed.advance(first))
            assertEquals(2, changed.advance(33_333_333L))

            val same = warmed(16_582_000L)
            assertEquals(0, same.advance(first))
            assertEquals(0, same.advance(33_164_000L))
            assertEquals(1, same.advance(49_746_000L))
        }
    }

    @Test fun switchCannotSpendTheLastFrameOrExceedThePhaseLimit() {
        // 16.64 ms 只有约 18 ms 余量，不够 1.5 拍。16.56 ms 片头已有两拍，
        // 若在早期额外等一拍，下一格会落后音轨约 48 ms。
        for ((half, cut, expected) in listOf(Triple(8_320_000L, 36, 19), Triple(8_280_000L, 35, 17))) {
            val clock = warmed(half)
            for (i in 0..cut) clock.advance(i * half)
            assertEquals(expected, clock.advance((cut + 3) * half))
        }
    }
}
