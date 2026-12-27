package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Test

class TrayGLResolveTest {
    @Test fun prefersFourAndKeepsColorPlusDepthWithinFortyMiB() {
        val all = intArrayOf(8, 4, 2, 1)
        fun samples(w: Int, h: Int) = TrayGLResolve.samples(w, h, all, all)
        assertEquals(4, samples(720, 1600))
        assertEquals(4, samples(1600, 720))
        assertEquals(2, samples(1080, 2400))
        assertEquals(0, samples(1440, 3200))
        assertEquals(0, samples(Int.MAX_VALUE, Int.MAX_VALUE))
    }

    @Test fun requiresTheSameSupportedSampleCountForBothAttachments() {
        val color = intArrayOf(8, 4, 2)
        assertEquals(2, TrayGLResolve.samples(720, 1600, color, intArrayOf(2)))
        assertEquals(0, TrayGLResolve.samples(720, 1600, color, intArrayOf(1)))
        assertEquals(0, TrayGLResolve.samples(720, 1600, intArrayOf(), color))
        assertEquals(0, TrayGLResolve.samples(1080, 2400, color, intArrayOf(4)))
    }
}
