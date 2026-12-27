package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MenuBookTest {
    @Test fun firstLaunchAndSwitchingScenesNeverCreatePoolsOrDraws() {
        val book = MenuBook()
        assertEquals(book, MenuBook.decode(null))
        assertTrue(book.pools.isEmpty())
        assertSame(book.pages, book.pages)

        listOf(Meal.BREAKFAST, Meal.LUNCH, Meal.DINNER).forEachIndexed { page, meal ->
            val selected = book.copy(page = page, quality = Quality.SAVER)
            assertTrue(selected.preview)
            assertEquals(Pool(meal, meal.title, emptyList()), selected.active)
            val round = Round()
            assertSame(round, round.start(selected, null, 1) { error("场景预览不能抽取") })
            assertEquals(1, selected.encode().lines().size)
            assertEquals(selected, MenuBook.decode(selected.encode()))
        }
    }

    @Test fun firstPoolFromLunchPreviewCanChangeSceneEvenAfterReopening() {
        val preview = MenuBook(page = 1, quality = Quality.FINE)
        assertTrue(preview.canChooseScene(preview.pools.size))
        val lunch = preview.active.copy(name = "带饭", dishes = listOf("炒饭"))
        val saved = preview.save(preview.pools.size, lunch)
        assertEquals(0, saved.page)
        assertFalse(saved.preview)
        assertEquals(listOf(lunch), saved.pools)
        assertEquals(listOf(Meal.LUNCH, Meal.BREAKFAST, Meal.DINNER), saved.pages.map { it.meal })
        assertEquals("0\tFINE\tv2\nLUNCH\t带饭\t炒饭", saved.encode())

        val opened = MenuBook.decode(saved.encode())
        assertTrue(opened.canChooseScene(0))
        val dinner = opened.save(0, lunch.copy(meal = Meal.DINNER))
        assertEquals(listOf(Meal.DINNER, Meal.BREAKFAST, Meal.LUNCH), dinner.pages.map { it.meal })
        assertEquals(Draw(5, Meal.DINNER, "炒饭", Quality.FINE), Round().start(dinner, null, 5).draw)
    }

    @Test fun sharedScenesKeepRealSlotsAndOnlyAppendMissingPreviews() {
        val work = Pool(Meal.LUNCH, "上班", listOf("鸡肉饭"))
        val weekend = Pool(Meal.LUNCH, "周末", listOf("手擀面"))
        val book = MenuBook(listOf(work, weekend), page = 3)
        assertTrue(book.preview)
        val breakfast = Pool(Meal.BREAKFAST, "早餐", emptyList())
        val dinnerPreview = Pool(Meal.DINNER, "晚餐", emptyList())
        assertEquals(listOf(work, weekend, breakfast, dinnerPreview), book.pages)
        val dinner = book.active.copy(name = "家常")
        val saved = book.save(book.pools.size, dinner)
        val reopened = MenuBook.decode(saved.encode())
        assertEquals(listOf(work, weekend, dinner), reopened.pools)
        assertEquals(2, reopened.page)
        assertFalse(reopened.preview)
        assertEquals(listOf(work, weekend, dinner, breakfast), reopened.pages)
        for (index in 0..3) assertTrue(reopened.canChooseScene(index))
        assertFalse(reopened.canChooseScene(4))
    }

    @Test fun clearingTheOnlyPoolDoesNotTurnItIntoAPreviewOrPermitARedraw() {
        val book = MenuBook().save(0, Pool(Meal.BREAKFAST, "上学", listOf("包子")))
        val shown = Round().start(book, null, 7).finish(7)
        assertEquals("包子", shown.draw!!.dish)
        val cleared = book.save(0, book.active.copy(dishes = emptyList()))
        assertFalse(cleared.preview)
        assertEquals("上学", cleared.active.name)
        for (menu in listOf(cleared, book.copy(page = 1))) {
            assertSame(shown, shown.start(menu, 7, 8) { error("空池或预览不能重抽") })
        }
    }

    @Test fun legacyEmptyPoolStaysRealAndKeepsItsSlotWhenAppending() {
        val raw = "1\tBALANCED\nBREAKFAST\t早市\t茶叶蛋\nLUNCH\t便当\nDINNER\t晚餐\t青菜"
        val old = MenuBook.decode(raw)
        assertEquals(raw, old.encode())
        assertFalse(old.preview)
        assertEquals(Pool(Meal.LUNCH, "便当", emptyList()), old.active)
        assertFalse(old.canChooseScene(1))
        val more = old.save(old.pools.size, Pool(Meal.LUNCH, "放假", listOf("煎饺")))
        val reopened = MenuBook.decode(more.encode())
        assertEquals(old.pools, reopened.pools.take(3))
        assertEquals(reopened.pools, reopened.pages)
        assertEquals(old.active, reopened.copy(page = 1).active)
        assertFalse(reopened.canChooseScene(1))
        assertTrue(reopened.canChooseScene(3))
    }

    @Test fun legacyPendingSnapshotRetainsItsSinglePoolAndOriginalPageNumber() {
        val raw = "0\tAUTO\nDINNER\t夜宵\t家里的馄饨\t豆浆"
        val snapshot = MenuBook.decode(raw)
        assertEquals(raw, snapshot.encode())
        assertEquals(listOf(Pool(Meal.DINNER, "夜宵", listOf("家里的馄饨", "豆浆"))), snapshot.pools)
        assertEquals(snapshot.pools.single(), snapshot.active)
        // 恢复方只接受第 0 页；损坏快照的页号不可被修正为 0。
        assertEquals(1, MenuBook.decode(raw.replaceFirst("0", "1")).page)
    }
}
