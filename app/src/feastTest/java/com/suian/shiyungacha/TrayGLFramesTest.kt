package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TrayGLFramesTest {
    private val pose = TrayPose(180f, 262f, 151f, 41f, 0f, 0f, 0f, 3.6f, 0f, 1f, 1f)
    private val meal = TrayGLFrame(listOf(TrayItem("tea_egg", pose)), 800f, 123f, 692f)

    @Test fun onlyOneWakeupPerBurstAndTheNewestSnapshotSurvivesReattach() {
        val frames = TrayGLFrames()
        assertTrue(frames.offer(meal))
        val next = meal.copy(items = listOf(TrayItem("custard", pose)))
        assertFalse(frames.offer(next))
        assertEquals(next, frames.take())
        assertFalse(frames.offer(next.copy()))
        assertEquals(next, frames.latest)
        assertTrue(frames.offer(meal))
        assertFalse(frames.offer(meal.copy(items = emptyList())))
        assertTrue(frames.take().items.isEmpty())
    }

    @Test fun verticalClipIsInvertedForGlAndRoundedInwards() {
        assertEquals(216, meal.glBottom(1600))
        assertEquals(1138, meal.glHeight(1600)) // [123,692) × 2
        val partial = meal.copy(clipTop = 123.1f, clipBottom = 691.9f)
        assertEquals(217, partial.glBottom(1600))
        assertEquals(1136, partial.glHeight(1600))
        assertEquals(0, meal.copy(clipTop = 760f).glHeight(1600))
        assertEquals(1280, meal.copy(viewHeight = 640f, clipTop = -10f).glHeight(1280))
    }

    @Test fun clearingTheTopSurfaceCancelsAnAlreadyDrawingPlateWithoutStarvingMotion() {
        val frames = TrayGLFrames()
        frames.offer(meal)
        val drawing = frames.take()
        val moving = listOf(TrayItem("tea_egg", pose.copy(x = 188f)))
        frames.offer(meal.copy(items = moving))
        assertTrue(frames.mayPresent(drawing))
        frames.offer(meal.copy(items = emptyList()))
        assertFalse(frames.mayPresent(drawing))
        val clear = frames.take()
        assertTrue(frames.mayPresent(clear))
        frames.offer(meal)
        assertFalse(frames.mayPresent(clear))
    }

    @Test fun platesHaveTheirOwnDirectSurfaceAndAsynchronousRedraw() {
        assertTrue(android.view.SurfaceView::class.java.isAssignableFrom(TraySurface::class.java))
        assertTrue(android.view.SurfaceHolder.Callback2::class.java.isAssignableFrom(TraySurface::class.java))
    }
}
