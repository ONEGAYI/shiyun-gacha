package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Test

class BeatPacerTest {
    @Test fun vivoBoundaryJitterDoesNotSkipFrames() {
        // vivo V16 control/r2.csv：tick 减去 run.base。旧时钟在这里漏掉 309、314、317。
        val ticks = longArrayOf(
            5_067_118_080, 5_083_989_888, 5_100_097_024, 5_116_743_168, 5_133_489_664,
            5_149_803_776, 5_167_006_976, 5_183_589_760, 5_199_928_704, 5_216_442_496,
            5_232_857_728, 5_250_385_664, 5_266_432_256, 5_283_216_768, 5_300_072_192,
            5_316_229_888, 5_332_623_360, 5_349_622_912,
        )
        val pacer = BeatPacer(683)
        assertEquals((304..321).toList(), ticks.map(pacer::advance))
    }

    @Test fun driftingPhaseNeverSkipsAnAlreadyDueFrame() {
        // 实测稳定段每拍约 16.584 ms，略快于片源，整片应多四个保持拍。
        val pacer = BeatPacer(683)
        val frames = (0..687).map { tick ->
            val jitter = if (tick == 0) 0 else if (tick % 2 == 0) -1_000_000 else 1_000_000
            pacer.advance(tick * 16_584_000L + jitter)
        }
        assertEquals(683, frames.last())
        assertEquals(4, frames.zipWithNext().count { (a, b) -> a == b })
        assertEquals((0..683).toList(), frames.distinct())
    }

    @Test fun cadenceWithVsyncJitterIsStableAt60_90_120Hz() {
        for (hz in listOf(60, 90, 120)) {
            val pacer = BeatPacer(683)
            val pattern = when (hz) {
                60 -> listOf(0, 1)
                90 -> listOf(0, 0, 1)
                else -> listOf(0, 0, 1, 1)
            }
            repeat(342 * pattern.size) { tick ->
                val jitter = longArrayOf(0, -2_000_000, 1_000_000, 2_000_000, -1_000_000)[tick % 5]
                val expected = 2 * (tick / pattern.size) + pattern[tick % pattern.size]
                assertEquals("$hz Hz vsync $tick", expected, pacer.advance(tick * 1_000_000_000L / hz + jitter))
            }
        }
    }

    @Test fun longStallJumpsToCurrentTimeAndLateCallbacksNeverRewind() {
        val pacer = BeatPacer(683)
        assertEquals(0, pacer.advance(-1))
        assertEquals(1, pacer.advance(16_666_666))
        assertEquals(3, pacer.advance(49_999_999))
        assertEquals(441, pacer.advance(7_350_000_000))
        assertEquals(441, pacer.advance(7_350_000_000))
        assertEquals(441, pacer.advance(7_330_000_000))
        assertEquals(442, pacer.advance(7_366_666_666))
        assertEquals(683, pacer.advance(11_400_000_000))
        assertEquals(683, pacer.advance(Long.MAX_VALUE))
    }

    @Test fun lastFramePlaysThroughAndResumeUsesOnlyRemainingDuration() {
        val pacer = BeatPacer(683)
        val paused = pacer.advance(8_200_000_000)
        assertEquals(492, paused)
        pacer.reset(paused)
        assertEquals(492, pacer.advance(0))
        assertEquals(493, pacer.advance(16_666_666))
        assertEquals(683, pacer.advance(3_183_333_333))
        assertEquals(false, pacer.finished(3_199_999_999))
        assertEquals(true, pacer.finished(3_200_000_000))
        pacer.reset(0)
        assertEquals(0, pacer.advance(0))
        assertEquals(683, pacer.advance(11_383_333_333))
        assertEquals(false, pacer.finished(11_399_999_999))
        assertEquals(true, pacer.finished(11_400_000_000))
        pacer.reset(683)
        assertEquals(683, pacer.advance(16_666_667))
        assertEquals(false, pacer.finished(16_666_666))
        assertEquals(true, pacer.finished(16_666_667))
    }
}
