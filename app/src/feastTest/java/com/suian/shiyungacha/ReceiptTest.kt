package com.suian.shiyungacha

import java.io.File
import java.io.IOException
import java.time.ZoneOffset
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class ReceiptTest {
    @get:Rule val temp = TemporaryFolder()
    private val file get() = File(temp.root, "dining.json")
    private fun reopen() = MealLedger(file, { 1000L }, { ZoneOffset.UTC })
    private val noodles = OrderSeat("main", "主食", "noodles", "牛肉面", foodId = "home:food/noodles",
        sharedTags = setOf("store"), variantId = "small", variantLabel = "食堂、小份", priceFen = 900L)
    private val tea = OrderSeat("drink", "饮品", "tea", "茶", photo = "tea.jpg",
        sharedTags = setOf("store"), priceFen = 200L)
    private val lunch = TableOrder("work", "公司午餐", Meal.LUNCH,
        Combination("工作日", mapOf("main" to 1, "drink" to 1), sameFacet = "shop", budgetFen = 1200L),
        listOf(noodles, tea), "lunch")

    @Test fun confirmingAnOfflineTableKeepsDifferentVariantsSeparateAndCountsAllPortions() {
        val ice = """{"group":"drink","category":"饮品","dish":"soy","name":"豆浆",
            "variantId":"cold","variantLabel":"冰、无糖","priceFen":300}"""
        val hot = """{"group":"drink","category":"饮品","dish":"soy","name":"豆浆",
            "variantId":"hot","variantLabel":"热、无糖","priceFen":0}"""
        file.writeText("""{"version":1,"migrated":true,"pending":[{
            "menu":"home","pool":"周末","meal":"BREAKFAST","token":"table",
            "plan":{"name":"三杯","counts":{"drink":3},"budgetFen":600},
            "seats":[$ice,$hot,$ice]}],"meals":[]}""")
        val ledger = reopen()
        val order = ledger.order("home")!!
        assertTrue(ledger.history().isEmpty())
        assertEquals(1000L, ledger.confirm(order))
        val after = reopen()
        val meal = after.history().single()
        assertEquals(listOf(2, 1), meal.dishes.map { it.quantity })
        assertEquals("豆浆（冰、无糖）×2、豆浆（热、无糖）", meal.summary())
        assertEquals("冰、无糖 · ¥3 / 份", meal.detail(0))
        assertEquals("热、无糖 · ¥0 / 份", meal.detail(1))
        assertEquals(600L, meal.estimatedFen)
        assertEquals(600L, meal.actualFen)
        assertEquals(setOf("soy"), after.recent("home", TableRules(recent = true)))
        val receipt = JSONObject(file.readText()).getJSONArray("meals").getJSONObject(0)
        assertEquals(600L, receipt.getLong("actualFen"))
        val saved = receipt.getJSONObject("order")
        assertEquals(600L, saved.getJSONObject("plan").getLong("budgetFen"))
        val seats = saved.getJSONArray("seats")
        assertEquals("cold", seats.getJSONObject(0).getString("variantId"))
        assertEquals("热、无糖", seats.getJSONObject(1).getString("variantLabel"))
        assertEquals(0L, seats.getJSONObject(1).getLong("priceFen"))
        assertEquals(300L, seats.getJSONObject(2).getLong("priceFen"))
    }

    @Test fun paidAmountAndOriginalPricesRemainIndependentThroughRemovalAndUndo() {
        assertTrue(reopen().replace(null, lunch))
        val ledger = reopen()
        assertEquals(lunch, ledger.order("work"))
        val stamp = ledger.confirm(lunch, actualFen = 1000L)!!
        assertNull(ledger.confirm(lunch, actualFen = 1500L))
        assertTrue(ledger.remove(stamp))
        val removed = reopen()
        assertNull(removed.order("work"))
        assertNull(removed.record(stamp))
        assertTrue(removed.restore(stamp))
        val restored = reopen()
        val record = restored.record(stamp)!!
        assertEquals(lunch, record.order)
        assertEquals(1000L, record.actualFen)
        val meal = restored.history().single()
        assertEquals("食堂、小份 · ¥9 / 份", meal.detail(0))
        assertEquals(1100L, meal.estimatedFen)
        assertEquals(1000L, meal.actualFen)
        assertTrue(restored.undoConfirm(lunch, stamp))
        val pending = reopen()
        assertEquals(lunch, pending.order("work"))
        assertTrue(pending.history().isEmpty())
        val again = pending.confirm(lunch)!!
        assertEquals(1100L, reopen().record(again)!!.actualFen)
    }

    @Test fun partialPricingDoesNotTurnIntoAKnownTotalAndFreeIsNotBlank() {
        val order = lunch.copy(plan = lunch.plan.copy(budgetFen = null),
            seats = listOf(noodles.copy(priceFen = null), tea))
        val ledger = reopen()
        assertTrue(ledger.replace(null, order))
        val stamp = ledger.confirm(order)!!
        val meal = reopen().history().single()
        assertEquals("食堂、小份 · 未标价", meal.detail(0))
        assertEquals("¥2 / 份", meal.detail(1))
        assertNull(meal.estimatedFen)
        assertNull(meal.actualFen)
        assertTrue(ledger.undoConfirm(order, stamp))
        assertNotNull(ledger.confirm(order, actualFen = 0L))
        assertEquals(0L, reopen().history().single().actualFen)
    }

    @Test fun prePriceTablesAndCorrectionsStayUnpricedUntilTheUserSuppliesAnActual() {
        file.writeText(requireNotNull(javaClass.getResource("/legacy-food/dining.json")).readText())
        val ledger = reopen()
        val pending = ledger.order("home")!!
        assertNull(pending.plan.budgetFen)
        assertTrue(pending.seats.all { it.variantId == null && it.variantLabel == null && it.priceFen == null })
        val old = ledger.history().single()
        assertNull(old.estimatedFen)
        assertNull(old.actualFen)
        val edit = beginCorrection(ledger, old)!!
        assertEquals("", edit.actualInput)
        assertEquals("糯米", edit.rows.single().name)
        assertTrue(edit.copy(actualInput = "7.5").save(ledger))
        val stamp = ledger.confirm(pending)!!
        val saved = reopen()
        assertNull(saved.record(stamp)!!.actualFen)
        assertEquals(750L, saved.record(old.stamp)!!.actualFen)
        assertTrue(saved.history().all { it.estimatedFen == null })
    }

    @Test fun unfinishedActualAndDishEditsResumeTogetherButOnlySaveChangesTheReceipt() {
        val ledger = reopen()
        assertTrue(ledger.replace(null, lunch))
        val stamp = ledger.confirm(lunch, 1000L)!!
        val meal = ledger.history().single()
        val edit = beginCorrection(ledger, meal)!!
        assertEquals("10", edit.actualInput)
        val amended = edit.replace(1, JournalDish("热饮", "豆浆", 2))
        for (invalid in listOf("-1", "1.001", "92233720368547758.08")) {
            val draft = amended.copy(actualInput = invalid)
            assertFalse(draft.valid)
            assertTrue(draft.saveDraft(ledger))
            assertEquals(draft, beginCorrection(reopen(), meal))
            assertFalse(draft.save(ledger))
            assertEquals(meal, reopen().history().single())
        }
        assertTrue(ledger.cancelDraft(stamp))
        assertEquals(edit, beginCorrection(ledger, meal))
        assertTrue(amended.copy(actualInput = "9.03").save(ledger))
        val after = reopen()
        val corrected = after.history().single()
        assertEquals(amended.rows, corrected.dishes)
        assertEquals("原记 茶 · ¥2 / 份", corrected.detail(1))
        assertEquals(1100L, corrected.estimatedFen)
        assertEquals(903L, corrected.actualFen)
        assertNull(after.draft(stamp))
        assertEquals(lunch, after.record(stamp)!!.order)
        val cleared = beginCorrection(after, corrected)!!.copy(actualInput = "")
        assertTrue(cleared.saveDraft(after))
        assertEquals(cleared, beginCorrection(reopen(), corrected))
        assertTrue(cleared.save(after))
        assertNull(reopen().history().single().actualFen)
    }

    @Test fun rejectedOrFailedWritesDoNotPublishOrLoseAnyAmounts() {
        val ledger = reopen()
        assertTrue(ledger.replace(null, lunch))
        assertFalse(ledger.replace(lunch, lunch.copy(seats = listOf(noodles.copy(priceFen = -1L), tea))))
        assertFalse(ledger.replace(lunch, lunch.copy(plan = lunch.plan.copy(budgetFen = -1L))))
        assertNull(ledger.confirm(lunch, -1L))
        val blocked = File(temp.root, "dining.json.new")
        assertTrue(blocked.mkdir())
        assertNull(ledger.confirm(lunch, 700L))
        assertEquals(lunch, reopen().order("work"))
        assertTrue(blocked.delete())
        val stamp = ledger.confirm(lunch, 700L)!!
        val edit = beginCorrection(ledger, ledger.history().single())!!.copy(actualInput = "8")
        assertFalse(ledger.correct(stamp, edit.rows, -1L))
        assertTrue(blocked.mkdir())
        assertFalse(edit.saveDraft(ledger))
        assertFalse(edit.save(ledger))
        assertFalse(ledger.undoConfirm(lunch, stamp))
        for (current in listOf(ledger, reopen())) {
            assertEquals(700L, current.record(stamp)!!.actualFen)
            assertEquals("7", beginCorrection(current, current.history().single())!!.actualInput)
            assertNull(current.order("work"))
        }
        assertTrue(blocked.delete())
        assertTrue(edit.save(ledger))
        assertEquals(800L, reopen().record(stamp)!!.actualFen)
    }

    @Test fun damagedMoneyFieldsAreNotTruncatedOrTreatedAsMissing() {
        val ledger = reopen()
        assertTrue(ledger.replace(null, lunch))
        assertNotNull(ledger.confirm(lunch))
        val valid = file.readText()
        for (bad in listOf(-1, 2.5, "0")) {
            val root = JSONObject(valid)
            val row = root.getJSONArray("meals").getJSONObject(0)
            row.put("actualFen", bad)
            file.writeText(root.toString())
            assertThrows(IOException::class.java) { reopen() }
            row.remove("actualFen")
            row.getJSONObject("order").getJSONArray("seats").getJSONObject(1).put("priceFen", bad)
            file.writeText(root.toString())
            assertThrows(IOException::class.java) { reopen() }
        }
    }
}
