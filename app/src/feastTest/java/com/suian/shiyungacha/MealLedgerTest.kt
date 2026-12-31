package com.suian.shiyungacha

import java.io.File
import java.io.IOException
import java.time.Instant
import java.time.ZoneId
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class MealLedgerTest {
    @get:Rule val temp = TemporaryFolder()
    private val file get() = File(temp.root, "orders")
    private val zone = ZoneId.of("Asia/Shanghai")
    private var now = Instant.parse("2026-12-20T15:58:00Z").toEpochMilli()
    private fun restart() = MealLedger(file, { now }, { zone })
    private val soy = OrderSeat("drink", "饮 · 品", "soy_milk", "豆浆", "soy_milk")
    private val oat = OrderSeat("drink", "饮 · 品", "pen", "豆浆", photo = "pen.jpg")
    private val breakfast = TableOrder("early", "我家的 · 早饭", Meal.BREAKFAST, "周末",
        listOf(soy, oat, soy))

    @Test fun pendingAndConfirmedPersistTheActualPlanButPreRuleOrdersStillOpen() {
        assertTrue(restart().replace(null, breakfast))
        val original = Combination("周末", mapOf("drink" to 3))
        val json = JSONObject(file.readText())
        val pending = json.getJSONArray("pending").getJSONObject(0)
        assertEquals(original, MenuCodec.plan(pending.getJSONObject("plan")))
        pending.remove("plan")
        file.writeText(json.toString())
        val old = restart()
        val order = old.order("early")!!
        assertEquals(original, order.plan)
        val stamp = old.confirm(order)!!
        val confirmed = JSONObject(file.readText()).getJSONArray("meals").getJSONObject(0)
        assertEquals(original, MenuCodec.plan(confirmed.getJSONObject("order").getJSONObject("plan")))
        assertEquals(breakfast, restart().record(stamp)!!.order)
    }

    @Test fun pendingAndHistoryAreOneCommitAndStaleActionsCannotResurrectAMeal() {
        val ledger = restart()
        assertTrue(ledger.replace(null, breakfast))
        assertEquals(listOf("豆浆", "豆浆", "豆浆"), restart().pending("early"))
        assertTrue(ledger.history().isEmpty())
        val stamp = ledger.confirm(breakfast)!!
        assertNull(ledger.confirm(breakfast))
        assertFalse(ledger.replace(breakfast, breakfast))
        val after = restart()
        assertTrue(after.pending("early").isEmpty())
        val one = after.history().single()
        assertEquals(listOf(2, 1), one.dishes.map { it.quantity })
        assertEquals("我家的 · 早饭", one.pool)
        assertEquals("饮 · 品", one.dishes.first().category)
        assertTrue(after.undoConfirm(breakfast, stamp))
        assertFalse(after.undoConfirm(breakfast, stamp))
        assertTrue(restart().history().isEmpty())
        assertEquals(breakfast, restart().order("early"))
    }

    @Test fun realWriteFailuresKeepOldFileAndOldMemoryForRetry() {
        val ledger = restart()
        assertTrue(ledger.replace(null, breakfast))
        val blocked = File(temp.root, "orders.new")
        assertTrue(blocked.mkdir())
        assertNull(ledger.confirm(breakfast))
        assertFalse(ledger.discard("early"))
        assertFalse(ledger.replace(breakfast, breakfast.copy(seats = listOf(oat))))
        for (current in listOf(ledger, restart())) {
            assertTrue(current.history().isEmpty())
            assertEquals(breakfast, current.order("early"))
        }
        assertTrue(blocked.delete())
        assertNotNull(ledger.confirm(breakfast))
        assertEquals(1, restart().history().size)
    }

    @Test fun editsSurviveOfflineAndDoNotReassignADishByTitle() {
        val ledger = restart()
        assertTrue(ledger.replace(null, breakfast))
        val stamp = ledger.confirm(breakfast)!!
        val before = ledger.history().single().dishes
        val edit = listOf(JournalDish("饮品", "", 3), before.last())
        assertTrue(ledger.saveDraft(stamp, edit))
        val next = restart()
        assertEquals(edit, next.draft(stamp))
        assertFalse(next.correct(stamp, edit))
        assertEquals(before, next.history().single().dishes)
        assertTrue(next.cancelDraft(stamp))
        assertNull(restart().draft(stamp))
        val corrected = listOf(JournalDish("冷饮", "牛奶、香蕉:🥛", 3), before.last())
        assertTrue(next.correct(stamp, corrected))
        val saved = restart()
        assertEquals(corrected, saved.history().single().dishes)
        assertEquals(setOf(oat.dishId), saved.recent("early", TableRules(recent = true)))
        val different = breakfast.copy(seats = listOf(oat), token = "other")
        assertTrue(saved.replace(null, different))
        assertTrue(saved.remove(stamp))
        assertTrue(saved.history().isEmpty())
        assertTrue(saved.recent("early", TableRules(recent = true)).isEmpty())
        assertFalse(saved.undoConfirm(breakfast, stamp))
        assertTrue(saved.restore(stamp))
        assertEquals(corrected, saved.history().single().dishes)
        assertEquals(different, restart().order("early"))
        assertNotEquals(stamp, saved.confirm(different))
        assertEquals(2, restart().history().size)
    }

    @Test fun recentMeansSameMenuSameIdOncePerNaturalDayWindowNotRollingHours() {
        val ledger = restart()
        val active = TableRules(recent = true)
        assertTrue(ledger.replace(null, breakfast))
        assertTrue(ledger.recent("early", active).isEmpty())
        ledger.confirm(breakfast)
        assertTrue(ledger.recent("other", active).isEmpty())
        assertTrue(ledger.recent("early", TableRules()).isEmpty())
        now = Instant.parse("2026-12-22T15:59:59Z").toEpochMilli()
        assertEquals(setOf("pen", "soy_milk"), ledger.recent("early", active))
        now += 1000
        assertTrue(ledger.recent("early", active).isEmpty())
        assertEquals(2, ledger.recent("early", active.copy(days = 4)).size)
    }

    @Test fun discardAndUndoAffectExactlyOneMenuAndNeverOverwriteANewerDraw() {
        val ledger = restart()
        val lunch = breakfast.copy(menuId = "lunch", meal = Meal.LUNCH, token = "other")
        assertTrue(ledger.replace(null, breakfast))
        assertTrue(ledger.replace(null, lunch))
        assertTrue(ledger.discard("early"))
        assertTrue(restart().pending("early").isEmpty())
        assertTrue(ledger.undoDiscard("early"))
        assertEquals(breakfast, restart().order("early"))
        assertTrue(ledger.discard("early"))
        val latest = breakfast.copy(seats = listOf(oat), token = "latest")
        assertTrue(ledger.replace(null, latest))
        assertFalse(ledger.undoDiscard("early"))
        assertEquals(latest, restart().order("early"))
        assertEquals(lunch, restart().order("lunch"))
        assertTrue(restart().history().isEmpty())
    }

    @Test fun migratesRealFeast19SnapshotsWithOldRulesOnlyOnce() {
        val pool = Pool(Meal.BREAKFAST, "早饭", listOf("糯米烧卖", "葱油饼", "甜、咸:🥟"))
        val book = MenuBook(listOf(pool, pool, pool))
        val old = FamilyMeals.session(book, false)
        assertTrue(old.open(false))
        val oldPlan = FamilyMeals.session(book, false).apply { configure(2, listOf(2, 1, 0)) }
        val legacy = FamilyMeals.session(book, true)
        assertTrue(legacy.open(false))
        val orders = mapOf(
            "pending.0" to FamilyMeals.pending(pool, legacy),
            "pending.1" to FamilyMeals.pending(pool, old),
            "plan.1" to oldPlan.pack(),
            "meal:99" to "\n旧餐\n点心 · 鲜、甜:🥟\n点心 · 鲜、甜:🥟",
        )
        val menus = List(3) { i -> MealMenu("legacy-$i", Meal.BREAKFAST, "早饭",
            listOf(MenuCategory("未分类", "未分类")),
            listOf(MenuDish("shaomai", "糯米烧卖", "shaomai"), MenuDish("scallion_pie", "葱油饼", "scallion_pie"),
                MenuDish("old-$i-2", "甜、咸:🥟"))) }
        val ledger = restart()
        val converted = ledger.migrate(book, menus, 1, orders)
        assertNull(converted.first().selected)
        assertNull(converted.last().selected)
        assertEquals("周末", converted[1].selected)
        assertEquals(mapOf("未分类" to 3), converted[1].presets.single().counts)
        assertTrue(converted.flatMap { it.dishes }.all { it.groups.isEmpty() })
        assertEquals(listOf("未分类"), ledger.order("legacy-0")!!.seats.map { it.category })
        val saved = ledger.order("legacy-1")!!
        assertEquals(listOf("主食", "点心", "未分类"), saved.seats.map { it.category })
        assertEquals(listOf("scallion_pie", "shaomai", "old-1-2"), saved.seats.map { it.dishId })
        assertEquals(listOf(JournalDish("点心", "鲜、甜:🥟", 2)), ledger.history().single().dishes)
        assertTrue(ledger.remove(99))
        assertTrue(ledger.discard("legacy-0"))
        assertNotNull(ledger.confirm(saved))
        val restored = restart()
        assertEquals(converted, restored.migrate(book, menus, 1, orders))
        assertTrue(restored.pending("legacy-0").isEmpty())
        assertTrue(restored.pending("legacy-1").isEmpty())
        assertEquals(1, restored.history().size)
        assertTrue(restored.restore(99))
    }

    @Test fun interruptedMigrationRetainsTheOldJournalAndCanBeRetriedWithoutAnyMenu() {
        val legacy = mapOf("meal:7" to "\n晚饭\n汤 · 蛋花汤")
        val ledger = restart()
        val blocked = File(temp.root, "orders.new")
        assertTrue(blocked.mkdir())
        assertThrows(IOException::class.java) {
            ledger.migrate(MenuBook(), emptyList(), 0, legacy)
        }
        assertTrue(ledger.history().isEmpty())
        assertTrue(blocked.delete())
        assertTrue(ledger.migrate(MenuBook(), emptyList(), 0, legacy).isEmpty())
        blocked.writeText("{")
        val next = restart()
        assertEquals("蛋花汤", next.history().single().dishes.single().name)
        assertTrue(next.correct(7, listOf(JournalDish("汤", "蔬菜汤", 2))))
        assertEquals("蔬菜汤", restart().history().single().dishes.single().name)
    }
}
