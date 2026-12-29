package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

class PlayheadTest {
    @Test fun theFirstSubmittedFrameAnchorsTheCamera() {
        val run = Playhead()
        run.submitted(10L, false)
        assertFalse(run.started)
        assertEquals(0f, run.frame(101_000_000), .0001f)
        run.submitted(150_000_000L, true)
        assertTrue(run.started)
        assertEquals(114f, run.frame(2_050_000_000), .0001f)
    }

    @Test fun firstDecodeCannotConsumeTheRisingSteamOrStartTheLidEarly() {
        val run=Playhead()
        // 首次启动本地播放器可能耗去若干次屏幕刷新；这些都不是已经演过的帧。
        run.submitted(100_000_000L, true, readyNs=209_000_000L)
        assertEquals(0L,run.elapsed(200_000_000L))
        assertEquals(1f,run.frame(225_666_667L),.001f)
        run.submitted(225_666_667L,true,readyNs=241_000_000L)
        assertEquals(288f,run.frame(5_009_000_000L),.001f)
        run.submitted(9_450_000_000L,true)
        assertNull(run.ending(9_450_000_000L))
        assertEquals("complete",run.ending(9_559_000_000L))
    }

    @Test fun neverFinishAtTheHandleOrBeforeTheTitleAndTail() {
        val run = Playhead()
        run.submitted(0L, true)
        for (i in 1..560) {
            val t = 1_000_000_000L * i / 60
            assertNull(run.ending(t))
            assertEquals(minOf(471, i).toFloat(),run.frame(t), .001f)
            run.submitted(t, true)
        }
        assertEquals("complete", run.ending(9_350_000_000))
    }

    @Test fun driverBackpressureCannotLoseTheTwoContactFrames() {
        val run = Playhead()
        run.submitted(0L, true)
        run.submitted(3_962_000_000, true)
        run.submitted(4_004_000_000, false)
        assertEquals(240f, run.frame(4_036_000_000), .001f)
        run.submitted(4_036_000_000, true)
        run.submitted(4_770_000_000, true)
        run.submitted(4_800_000_000, false)
        assertEquals(288f, run.frame(4_833_000_000), .001f)
        run.submitted(4_833_000_000, true)
        assertEquals(294f,run.frame(4_900_000_000), .001f)
        run.submitted(7_830_000_000, true)
        run.submitted(7_855_000_000, false)
        assertNull(run.ending(9_351_000_000L))
        run.submitted(9_355_000_000L, true)
        assertEquals("complete", run.ending(9_400_000_000))
    }

    @Test fun aFrameMustNotInterpolateAcrossTheFlashCut() {
        val run=Playhead()
        run.submitted(0,true)
        for (n in arrayOf(250.18,251.3,251.8,252.2,252.6)) {
            val now=(n*1e9/60).toLong()
            val sample=run.frame(now)
            assertFalse("两台相机之间不可漫游", sample>251f && sample<252f)
            assertTrue(kotlin.math.abs(sample-n)<.501)
        }
    }

    @Test fun starvationHasAnExit() {
        val run = Playhead()
        run.submitted(0, false)
        assertEquals("error", run.ending(1_500_000_000L))
        val stuck = Playhead()
        stuck.submitted(0, true)
        assertEquals("error", stuck.ending(10_600_000_000L))
    }

    @Category(BakedAssets::class)
    @Test fun originalImpactPulseComesFromTheShotNotAnExtraWhiteout() {
        val rail = Rail(java.io.File(Original.stage,"rail.bin").readBytes())
        val sample = FloatArray(rail.stride)
        fun strength(n:Float):Float {
            rail.sample(n,sample)
            return sample[24] * sample[28]
        }
        assertTrue(strength(241f)>1f)
        assertTrue(strength(241f)>strength(237f)*4)
        assertTrue(strength(249f)<.01f)
    }
}
