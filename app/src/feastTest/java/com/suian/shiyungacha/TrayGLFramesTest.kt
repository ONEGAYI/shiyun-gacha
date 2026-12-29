package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class TrayGLFramesTest {
    private val pose = TrayPose(180f, 262f, 151f, 41f, 0f, 0f, 0f, 3.6f, 0f, 1f, 1f)
    private val meal = TrayGLFrame(listOf(TrayItem("tea_egg", pose)), 800f, 123f, 692f)

    @Test fun aFasterPlateLayerCannotOpenTheCurtainAheadOfItsCanvas() {
        val shown = mutableListOf<TrayGLFrame>()
        val gate = CurtainGate { shown.add(it) }
        fun shot(f: Int) = meal.copy(film = GustFrame(f, .5f, .55f, .74f, .6f, 0f, 0f))
        // 首张揭帘底片到达时可能还未预注册提交回调。
        val first = checkNotNull(gate.submit(shot(220)))
        assertTrue(gate.watching)
        assertTrue(shown.isEmpty())
        first.run()
        val a = gate.beforeDraw()
        gate.submit(shot(221))
        val b = gate.beforeDraw()
        gate.submit(shot(222))
        assertEquals(shot(220), shown.last())
        a.run()
        assertEquals(shot(221), shown.last())
        b.run()
        assertEquals(shot(222), shown.last())
        // 跳过和离开遮挡期立即发布。迟到或乱序的回调不能把帘子盖到新桌上。
        val stale = gate.beforeDraw()
        gate.submit(shot(223))
        val fresh = gate.beforeDraw()
        gate.submit(shot(229))
        fresh.run()
        stale.run()
        assertEquals(shot(229), shown.last())
        val skipped = gate.beforeDraw()
        gate.submit(shot(230))
        gate.submit(meal)
        skipped.run()
        assertFalse(gate.watching)
        assertEquals(meal, shown.last())
        gate.submit(shot(238))
        assertEquals(shot(238), shown.last())
    }

    @Test fun unfoldingDinnerDoesNotPutTheNextBowlOnThePreviousLid() {
        val sheet = PaperSheet(FloatArray(130) { 1f }.also { data ->
            for (face in 0..8) data[120+face] = face.toFloat()
        })
        val mask = java.nio.ByteBuffer.allocateDirect(FoldFrame.WIDTH * FoldFrame.HEIGHT)
        fun dinner(i: Int) = meal.copy(film = FoldFrame(i, pose, sheet, mask.takeIf { i in 182..202 }))
        val shown = mutableListOf<TrayGLFrame>()
        val gate = CurtainGate { shown.add(it) }
        val first = checkNotNull(gate.submit(dinner(182)))
        assertTrue(gate.watching && shown.isEmpty())
        first.run()

        val lid = gate.beforeDraw()
        val gap = dinner(187)
        gate.submit(gap)
        assertEquals(182, shown.last().film?.index)
        lid.run()
        assertEquals(gap, shown.last())

        // 跳过与纸翼完全放下时的提交都不能被先前的异步回调覆盖。
        val pending = gate.beforeDraw()
        gate.submit(dinner(188))
        gate.submit(meal)
        pending.run()
        assertEquals(meal, shown.last())
        val last = checkNotNull(gate.submit(dinner(202)))
        val opened = dinner(203)
        gate.submit(opened)
        last.run()
        assertFalse(gate.watching)
        assertEquals(opened, shown.last())
    }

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
