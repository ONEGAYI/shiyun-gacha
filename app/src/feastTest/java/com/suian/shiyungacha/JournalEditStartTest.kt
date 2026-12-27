package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import java.time.ZoneId

class JournalEditStartTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun interruptionEvenBeforeTheFirstKeystrokeKeepsTheRightReceipt() {
        val file = File(folder.root, "history")
        val timestamp = Instant.parse("2026-12-26T16:05:00Z").toEpochMilli()
        fun read() = MealLedger(file, { timestamp }, { ZoneId.of("Asia/Shanghai") })
        val ledger = read()
        val drink = MenuCategory("drink", "饮品")
        val menu = MealMenu("weekend", Meal.BREAKFAST, "周末", listOf(drink),
            listOf(MenuDish("soy_milk", "豆浆", "soy_milk", setOf(drink.id))))
        val table = checkNotNull(DiningTable.serve(ledger, menu, Combination(counts = mapOf("drink" to 1)),
            TableRules(), Quality.AUTO))
        assertTrue(table.confirm())
        val meal = ledger.history().single()
        val editor = checkNotNull(beginCorrection(ledger, meal))
        assertEquals(meal.dishes, read().draft(timestamp))
        val changed = editor.replace(0, JournalDish("热饮", "牛奶", 2))
        assertTrue(ledger.saveDraft(timestamp, changed.rows))
        assertEquals(meal, read().history().single())
        assertEquals(changed, beginCorrection(read(), meal))
        assertTrue(ledger.cancelDraft(timestamp))
        assertNull(read().draft(timestamp))
        assertEquals(meal, read().history().single())

        assertTrue(ledger.correct(timestamp, changed.rows))
        assertTrue(table.refresh())
        assertEquals(listOf("牛奶", "牛奶"), table.state.wall.map(DishCard::title))
        assertEquals("已定，第2份，热饮，牛奶", table.state.receiptDescription(1))
        assertEquals(listOf(changed.rows), read().history().map { it.dishes })
        assertTrue(ledger.remove(timestamp))
        assertFalse(table.refresh())
        assertTrue(read().pending(menu.id).isEmpty())
        assertTrue(ledger.restore(timestamp))
        assertTrue(table.refresh())
        assertTrue(table.undoConfirm())
        assertEquals(WallMode.PENDING, wallMode(Page.WALL, -1, table.stamp))
        assertEquals(listOf("豆浆"), read().pending(menu.id))
        assertTrue(read().history().isEmpty())
    }
}
