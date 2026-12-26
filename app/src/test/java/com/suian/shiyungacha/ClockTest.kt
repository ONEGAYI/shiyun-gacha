package com.suian.shiyungacha
import org.junit.Assert.*
import org.junit.Test

class ClockTest {
    @Test fun triggerPointsUseTimeNotFrameCount() {
        assertEquals(0f, stageFrame(0), .0001f)
        assertEquals(80f, stageFrame(1_333_333_333), .0001f)
        assertEquals(114f, stageFrame(1_900_000_000), .0001f)
        assertEquals(183f, stageFrame(3_050_000_000), .0001f)
        assertEquals(240f, stageFrame(4_000_000_000), .0001f)
        assertEquals(288f, stageFrame(4_800_000_000), .0001f)
        assertEquals(402f, stageFrame(6_700_000_000), .0001f)
        assertEquals(471f, stageFrame(7_850_000_000), .0001f)
        assertEquals(471f, stageFrame(9_350_000_000), .0001f)
        assertEquals(9350L, Take.DURATION_MS)
    }
    @Test fun tiersAndCadence() {
        val low = dimensions(1260,2800,Quality.SAVER)
        val mid = dimensions(1260,2800,Quality.BALANCED)
        val high = dimensions(1260,2800,Quality.FINE)
        assertEquals(540, low.w); assertEquals(30, low.fps)
        assertEquals(720, mid.w); assertEquals(1600, mid.h); assertEquals(60,mid.fps)
        assertEquals(900, high.w); assertEquals(2000,high.h)
        val step = FrameStepper(60)
        assertEquals(60, (0 until 120).count { step.shouldSubmit(1_000_000_000L*it/120) })
    }
    @Test fun noBurstAfterMissedVsync() {
        val clock = FrameStepper(30)
        assertTrue(clock.shouldSubmit(0))
        assertFalse(clock.shouldSubmit(16_666_666))
        assertTrue(clock.shouldSubmit(33_333_333))
        assertTrue(clock.shouldSubmit(151_000_000))
        assertFalse(clock.shouldSubmit(156_000_000))
    }
    @Test fun autoProtectsBudget() {
        assertEquals(Quality.BALANCED, pickAuto(null,false))
        assertEquals(Quality.SAVER,pickAuto(55f,false))
        assertEquals(Quality.SAVER,pickAuto(11f,true))
    }
}
