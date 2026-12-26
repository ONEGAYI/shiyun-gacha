package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class ScreeningPathTest {
    @Test fun onlyThePrivateTestRequestEnablesReadback() {
        assertNull(ScreeningRequest.parse("1"))
        assertNull(ScreeningRequest.parse("0 direct plain"))
        assertNull(ScreeningRequest.parse("6 pace plain"))
        assertNull(ScreeningRequest.parse("2 direct bad"))
        assertNull(ScreeningRequest.parse("1 direct plain ../file"))
        assertNull(ScreeningRequest.parse("3 direct witness"))
        assertNull(ScreeningRequest.parse("2 locked witness"))
        assertEquals(ScreeningRequest(2,PathMode.LOCKED,false),ScreeningRequest.parse("2 locked plain"))
        assertEquals(ScreeningRequest(2, PathMode.BASE, true), ScreeningRequest.parse("2 base witness"))
        assertEquals(ScreeningRequest(3, PathMode.DIRECT, false), ScreeningRequest.parse("3 direct plain"))
        assertEquals(ScreeningRequest(1, PathMode.PACE, false), ScreeningRequest.parse("1 pace plain"))
    }

    @Test fun onlyTheLiveFixedRateFilmRequestsASeamlessDisplayMatch() {
        assertEquals(60, PathMode.LOCKED.surfaceFps(1,false,36))
        assertNull(PathMode.LOCKED.surfaceFps(0,false,36))
        assertNull(PathMode.LOCKED.surfaceFps(1,true,36))
        assertNull(PathMode.LOCKED.surfaceFps(1,false,30))
        assertNull(PathMode.DIRECT.surfaceFps(1,false,36))
        assertNull(PathMode.PACE.surfaceFps(1,false,36))
    }

    @Test fun privateProofAndLegacyStayOnTheTexturePath() {
        assertFalse(PathMode.DIRECT.useSurface(0, false))
        assertFalse(PathMode.DIRECT.useSurface(1, true))
        assertFalse(PathMode.BASE.useSurface(1, false))
        assertFalse(PathMode.PACE.useSurface(1, false))
        assertTrue(PathMode.DIRECT.useSurface(1, false))
        assertTrue(PathMode.LOCKED.useSurface(1,false))
        assertFalse(PathMode.LOCKED.useSurface(1,true))
    }
}
