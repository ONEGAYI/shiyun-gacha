package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class FeastAccessTest {
    @Test fun scrollingNeverLetsSwapTouchTheConfirmationOrTitle() {
        val layout = PlaceSettings(12, 800f)
        for (y in listOf(121f, 400f, 694.75f)) {
            val center = swapCenter(y, layout.head, 800f - layout.tail)
            assertTrue(center - 21f >= layout.head)
            assertTrue(center + 21f <= 800f - layout.tail)
            assertTrue(kotlin.math.abs(center - y) <= 21f)
        }
    }

    @Test fun faultReplacesEveryPageIncludingLoadingAndPendingMeal() {
        for (page in listOf(Page.WAIT, Page.OPEN, Page.WALL, Page.MENU, Page.BOOK, Page.HOME)) {
            assertEquals(page, page.visible(false))
            val error = page.visible(true)
            assertEquals(Page.ERROR, error)
            assertTrue(error.exitsOnBack)
            assertFalse(error == Page.WALL || error == Page.OPEN)
        }
        assertFalse(Page.WALL.exitsOnBack)
        assertFalse(Page.OPEN.exitsOnBack)
    }
}
