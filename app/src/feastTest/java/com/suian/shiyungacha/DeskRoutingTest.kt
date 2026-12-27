package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class DeskRoutingTest {
    @Test fun rapidSecondTapCannotBecomeANewActionUnderTheSameFinger() {
        val accept = DeskTap("就吃这个", 257f, 738f, 3000L)
        assertTrue(accept.blocks("看食记", 257f, 738f, 3140L))
        assertFalse(accept.blocks("看食记", 257f, 738f, 3500L))
        assertFalse(accept.blocks("撤销定餐", 94f, 738f, 3140L))
        val skip = DeskTap("跳过动画", 313f, 48f, 3000L)
        assertTrue(skip.blocks("恢复上一桌", 301f, 53f, 3090L))
        val plus = DeskTap("增加主食", 104f, 368f, 3000L)
        assertFalse(plus.blocks("增加主食", 104f, 368f, 3100L))
    }

    @Test fun aCompactWallLeaves48dpForTouchWithoutCrossingTheTitleOrDecisionBar() {
        for (height in listOf(675f, 800f, 920f)) {
            val layout = PlaceSettings(16, height)
            for (i in 0 until 16) {
                val y = layout.seat(i, layout.follow(i)).caption + 29f
                val center = swapCenter(y, layout.head, height - layout.tail, 27f)
                assertTrue(center - 27f >= layout.head)
                assertTrue(center + 27f <= height - layout.tail)
                assertTrue(kotlin.math.abs(center - y) <= 27f)
            }
        }
    }

    @Test fun theReceiptStaysOnTheWallWithoutAnyPendingOrStaleActions() {
        assertEquals(WallMode.PENDING, wallMode(Page.WALL, -1, null))
        assertEquals(WallMode.CONFIRMED, wallMode(Page.WALL, -1, 123L))
        assertEquals(WallMode.LOCKED, wallMode(Page.WALL, 0, null))
        assertEquals(WallMode.LOCKED, wallMode(Page.OPEN, -1, null))
        assertEquals(WallMode.LOCKED, wallMode(Page.BOOK, -1, 123L))
        assertEquals(DeskBack.RECEIPT, Page.BOOK.back(true))
        assertEquals(WallMode.PENDING, wallMode(Page.WALL, -1, null))
    }

    @Test fun onlyANewlyDealtTableStartsTheShowAndBackSkipsBeforeLeaving() {
        val pending = Page.start(reveal = true, hasWall = true)
        assertEquals(Page.WAIT, pending)
        assertEquals(DeskBack.SKIP, pending.back(true))
        assertEquals(DeskBack.SKIP, Page.OPEN.back(true))
        val restored = Page.start(reveal = false, hasWall = true)
        assertEquals(Page.WALL, restored)
        assertEquals(DeskBack.EXIT, restored.back(true))
        assertEquals(DeskBack.DISCARD_PROMPT, restored.back(false))
        assertEquals(Page.HOME, Page.start(reveal = false, hasWall = false))
    }
}
