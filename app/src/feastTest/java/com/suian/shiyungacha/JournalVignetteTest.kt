package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class JournalVignetteTest {
    @Test fun narrowOrTallHeaderKeepsTheDateColumnClear() {
        for ((width, height) in listOf(320f to 116f, 360f to 116f, 1080f to 540f)) {
            val frame = JournalVignette.Frame(width, height)
            assertEquals(width * .45f, frame.left, .001f)
            assertTrue(frame.top >= 0f)
            assertEquals(width, frame.left + 198f * frame.scale, .001f)
            assertEquals(height, frame.top + 116f * frame.scale, .001f)
        }
    }

    @Test fun wideHeaderKeepsTheWholePrintAtBottomRightWithoutStretching() {
        for (width in listOf(412f, 720f)) {
            val frame = JournalVignette.Frame(width, 116f)
            assertEquals(1f, frame.scale, .001f)
            assertEquals(width - 198f, frame.left, .001f)
            assertEquals(0f, frame.top, .001f)
        }
    }
}
