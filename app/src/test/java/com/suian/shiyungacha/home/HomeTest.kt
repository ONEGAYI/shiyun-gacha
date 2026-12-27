package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class HomeTest {
    @Test fun invisibleNamesCannotBeSavedAsPoolsOrDishes() {
        listOf("", "　 ", "\u200B", "\uFEFF", " \u200D\u2060\uFE0F ").forEach {
            assertFalse(it.singleLineName().hasVisibleName())
        }
    }

    @Test fun pasteRemovesLineAndParagraphBreaksWithoutBreakingEmoji() {
        assertEquals("菜名三行", "菜\u2028名\u2029三行\r\n\t".singleLineName())
        listOf("爸爸的拿手菜", "👩‍🍳", "☕️").forEach {
            assertEquals(it, it.singleLineName())
            assertTrue(it.hasVisibleName())
        }
    }

    @Test fun mealSwitchDrawsOnlyFromTheSelectedPool() {
        val pools = listOf(
            Pool(Meal.BREAKFAST, "早点", listOf("茶叶蛋")),
            Pool(Meal.LUNCH, "家常", listOf("面条", "米饭")),
            Pool(Meal.DINNER, "晚餐", listOf("蒸鱼", "豆腐")),
        )
        val book = MenuBook(pools)
        assertTrue(Round().start(book, null, 1).playing)
        listOf(1, 2).forEach { page ->
            val selected = book.copy(page = page, quality = Quality.SAVER)
            val round = Round().start(selected, null, 2) { it - 1 }
            assertFalse(round.playing)
            assertEquals(Draw(2, pools[page].meal, pools[page].dishes.last(), Quality.SAVER), round.draw)
        }
    }

    @Test fun legacyMenuV1KeepsFourthPoolSceneEditable() {
        val raw = "3\tFINE\nBREAKFAST\t早点\t鸡蛋\nLUNCH\t午餐\t面\nDINNER\t晚餐\t汤\nDINNER\t夜宵\t馄饨"
        val book = MenuBook.decode(raw)
        for (index in 0..2) assertFalse(book.canChooseScene(index))
        assertTrue(book.canChooseScene(3))
        assertTrue(book.canChooseScene(book.pools.size)) // 新建
        val updated = book.save(3, book.active.copy(meal = Meal.BREAKFAST))
        val reopened = MenuBook.decode(updated.encode())
        assertEquals(raw.replace("DINNER\t夜宵", "BREAKFAST\t夜宵"), reopened.encode())
        assertTrue(reopened.canChooseScene(3))
        assertTrue(Round().start(reopened, null, 1).playing)
    }

    @Test fun finishAndSkipOnlyRevealTheExistingChoice() {
        val book = MenuBook().save(0, Pool(Meal.BREAKFAST, "早点", listOf("甲", "乙", "丙")))
        var calls = 0
        val first = Round().start(book, null, 31) { size ->
            calls++
            assertEquals(3, size)
            1
        }
        assertEquals("乙", first.draw!!.dish)
        assertEquals(first, first.start(book, null, 32) { fail(); 0 })
        assertEquals(first, first.finish(30))
        val revealed = first.finish(31)
        assertSame(first.draw, revealed.draw)
        assertFalse(revealed.playing)
        assertEquals(revealed, revealed.finish(31))
        assertEquals(1, calls)

        val again = revealed.start(book, 31, 32) { 1 }
        assertEquals(first.draw.dish, again.draw!!.dish)
        assertEquals(32L, again.draw.id)
        assertTrue(again.playing)
        assertEquals(again, again.finish(31))
        val second = again.finish(32)
        assertEquals(second, second.start(book, 31, 33) { fail(); 0 })
    }

    @Test fun editedAndNewPoolsSurviveOfflineReopenIncludingAnEmptyPool() {
        val empty = MenuBook().save(0, Pool(Meal.BREAKFAST, "早点", emptyList()))
        assertEquals(Round(), Round().start(empty, null, 1) { fail(); 0 })
        val custom = Pool(Meal.DINNER, "加班夜宵", listOf("爸爸的拿手菜", "🍜 · 面|条,12"))
        val book = empty.save(empty.pools.size, custom).copy(quality = Quality.FINE)
        assertEquals(listOf(empty.active, custom), book.pools)
        assertEquals(custom, book.active)
        assertEquals(book, MenuBook.decode(book.encode()))
        assertEquals(empty.active, MenuBook.decode(book.encode()).pools[0])
        assertEquals(MenuBook(), MenuBook.decode(null))
    }
}
