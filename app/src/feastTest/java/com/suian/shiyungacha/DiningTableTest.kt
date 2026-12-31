package com.suian.shiyungacha

import java.io.File
import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class DiningTableTest {
    @get:Rule val temp = TemporaryFolder()
    private val file get() = File(temp.root, "ledger")
    private val bun = MenuDish("buns", "鲜肉包", "buns", setOf("main"))
    private val toast = MenuDish("my-toast", "土司 · 脆:🥖", groups = setOf("main"), photo = "toast.jpg")
    private val tea = MenuDish("tea", "甜茶", groups = setOf("drink"))
    private val plan = Combination("周末", mapOf("main" to 1, "drink" to 1))
    private val menu = MealMenu("family", Meal.LUNCH, "午饭",
        listOf(MenuCategory("main", "主食"), MenuCategory("drink", "饮品")),
        listOf(toast, tea))

    @Test fun changeVariantAndDishUseLiveOptionsButKeepTheOtherSeatsOriginalPrice() {
        val temperature = DishFacet("temp", "温度", mapOf("cold" to "冰", "hot" to "热"), draw = true)
        val drink = tea.copy(priceFen = 300, defaultVariantId = "a", variants = listOf(
            DishVariant("a", setOf("cold")), DishVariant("b", setOf("hot"), 0, VariantAppearance(photo = "hot.jpg"))))
        val first = menu.copy(dishes = listOf(bun.copy(priceFen = 900), drink), facets = listOf(temperature))
        val limit = plan.copy(budgetFen = 1200)
        val rules = TableRules(RepeatRule.NEVER)
        val initial = DiningTable.serve(MealLedger(file), first, limit, rules, Quality.AUTO)!!
        val revised = first.copy(dishes = listOf(bun.copy(priceFen = 800), toast.copy(priceFen = 1100),
            drink.copy(priceFen = 350)))
        val table = DiningTable.resume(MealLedger(file), revised, rules, Quality.AUTO)!!
        val state = table.state
        assertEquals(initial.state.wall, state.wall)
        assertEquals("冰，¥3", state.lines[1].detail)
        assertEquals("预计合计 ¥12", table.bill.estimate)
        assertEquals("预算余额 ¥0", table.bill.balance)
        assertFalse(state.canSwap(0))
        assertFalse(state.canSwap(1))
        assertTrue(state.canChangeVariant(1))

        val blocked = File(temp.root, "ledger.new")
        assertTrue(blocked.mkdir())
        assertFalse(table.changeVariant(1))
        assertEquals("冰，¥3", state.lines[1].detail)
        assertEquals("预算余额 ¥0", table.bill.balance)
        assertTrue(blocked.delete())
        assertTrue(table.changeVariant(1))
        assertEquals("热，免费", state.lines[1].detail)
        assertEquals("hot.jpg", DishCard.photo(state.wall[1]))
        assertEquals(tea.id, DishCard.id(state.wall[1]))
        assertEquals("预计合计 ¥9", table.bill.estimate)
        assertFalse(state.canChangeVariant(1)) // 冰茶现价 3.50，原格主食仍计 9 元。
        assertFalse(table.changeVariant(1))
        assertTrue(table.swap(0))
        val pending = MealLedger(file).order(menu.id)!!
        assertEquals(listOf(toast.id, tea.id), pending.seats.map { it.dishId })
        assertEquals("预算余额 ¥1", table.bill.balance)
        assertTrue(table.redraw())
        assertEquals("预计合计 ¥11.50", table.bill.estimate)
        assertTrue(table.restore())
        assertEquals(pending, MealLedger(file).order(menu.id))
        assertEquals("热，免费", state.lines[1].detail)
        assertTrue(table.confirm(actualFen = 1030))
        assertEquals("实付 ¥10.30", table.bill.actual)
        assertEquals("预计合计 ¥11", table.bill.estimate)
        assertEquals(1030L, MealLedger(file).record(table.stamp!!)!!.actualFen)
        assertFalse(state.canSwap(0))
        assertFalse(table.changeVariant(1))
        assertTrue(table.undoConfirm())
        assertTrue(state.canSwap(0))
        assertTrue(table.confirm())
        assertEquals(1100L, MealLedger(file).record(table.stamp!!)!!.actualFen)
    }

    @Test fun aMissingPriceDoesNotTurnTheSubtotalIntoAnEstimateOrForceAnActualPayment() {
        val temperature = DishFacet("temp", "温度", mapOf("cold" to "冰", "hot" to "热"), draw = true)
        val drink = tea.copy(defaultVariantId = "a", variants = listOf(
            DishVariant("a", setOf("cold")), DishVariant("b", setOf("hot"))))
        val mixed = menu.copy(dishes = listOf(bun.copy(priceFen = 900), drink), facets = listOf(temperature))
        val table = DiningTable.serve(MealLedger(file), mixed, plan, TableRules(), Quality.AUTO)!!
        val before = table.state.wall
        assertTrue(table.changeVariant(1))
        assertEquals(before, table.state.wall)
        assertEquals("热，未标价", table.state.lines[1].detail)
        assertEquals("未标价", table.state.lines[1].price)
        assertEquals("预计合计 未知", table.bill.estimate)
        assertNull(table.bill.balance)
        assertTrue(table.confirm())
        assertFalse(table.state.canChangeVariant(1))
        assertNull(MealLedger(file).record(table.stamp!!)!!.actualFen)
        assertTrue(table.undoConfirm())
        assertTrue(table.state.canChangeVariant(1))
        assertTrue(table.confirm(actualFen = 0))
        assertEquals(0L, MealLedger(file).record(table.stamp!!)!!.actualFen)
        assertEquals("实付 ¥0", table.bill.actual)
    }

    @Test fun sameArtDoesNotBlockAnotherDishOrTransferHistoryWhenTheArtChanges() {
        val second = bun.copy(id = "veggie", name = "菜包")
        val third = bun.copy(id = "sweet", name = "豆沙包")
        val pair = menu.copy(dishes = listOf(bun, second))
        val double = Combination(counts = mapOf("main" to 2))
        val rules = TableRules(repeat = RepeatRule.NEVER, recent = true)
        val ledger = MealLedger(file, { 1000L })
        val first = DiningTable.serve(ledger, pair, double, rules, Quality.AUTO)!!
        assertEquals(setOf("buns", "veggie"), first.state.wall.map(DishCard::id).toSet())
        assertFalse(first.state.canSwap(0))
        val all = pair.copy(dishes = pair.dishes + third)
        val resumed = DiningTable.resume(ledger, all, rules, Quality.AUTO)!!
        assertTrue(resumed.swap(0))
        assertEquals("sweet", DishCard.id(resumed.state.wall.first()))
        assertEquals(first.state.wall.last(), resumed.state.wall.last())
        assertTrue(resumed.confirm())
        val changed = all.copy(dishes = pair.dishes + third.copy(model = null, foodId = null, photo = "new.jpg"))
        val reopened = MealLedger(file, { 1000L })
        val remaining = DishCard.id(first.state.wall.last())!!
        assertEquals(setOf("sweet", remaining), reopened.recent(changed, rules))
        assertTrue(reopened.recent(changed.copy(id = "other"), rules).isEmpty())
        assertEquals(setOf(remaining), reopened.recent(pair, rules))
    }

    @Test fun resumeUsesOriginalPositionAndPhotoButReplacementAndRedrawOnlyUseLatestMenu() {
        val fresh = DiningTable.serve(MealLedger(file), menu, plan, TableRules(), Quality.AUTO)!!
        assertTrue(fresh.reveal)
        val wall = fresh.state.wall
        assertEquals(listOf(toast.name, tea.name), MealLedger(file).pending(menu.id))
        assertEquals("toast.jpg", DishCard.photo(wall.first()))
        assertEquals(toast.id, DishCard.id(wall.first()))
        val revised = menu.copy(name = "新菜单", dishes = listOf(bun, tea.copy(name = "香茶")),
            categories = listOf(MenuCategory("main", "面点"), menu.categories.last()))
        val current = MealLedger(file)
        val muted = TableRules(music = false, effects = false)
        val table = DiningTable.resume(current, revised, muted, Quality.FINE)!!
        assertFalse(table.reveal)
        assertEquals(Meal.LUNCH, table.meal)
        assertEquals(Quality.FINE, table.quality)
        assertEquals(muted, table.rules)
        val state = table.state
        assertEquals(wall, state.wall)
        assertTrue(state.canSwap(0))
        assertFalse(state.canSwap(1))
        assertTrue(table.swap(0))
        assertSame(state, table.state)
        assertEquals(listOf(DishCard.key(OrderSeat("main", "面点", "buns", "鲜肉包", "buns")), wall.last()), state.wall)
        assertEquals("buns", DishCard.id(state.wall.first()))
        assertEquals(listOf("鲜肉包", "甜茶"), MealLedger(file).pending(menu.id))
        assertEquals("面点", state.groups[state.groupAt(0)].label)
        assertFalse(table.swap(1, true))
        assertTrue(table.redraw())
        assertEquals(listOf("鲜肉包", "香茶"), MealLedger(file).pending(menu.id))
        assertEquals(plan, current.order(menu.id)!!.plan)
    }

    @Test fun aReplacementAsksOnlyWhenDuplicatesAreTheOnlyAlternatives() {
        val pair = menu.copy(dishes = listOf(bun, toast))
        val double = Combination(counts = mapOf("main" to 2))
        val ledger = MealLedger(file)
        for (rule in RepeatRule.entries) {
            DiningTable.serve(ledger, pair, double, TableRules(), Quality.AUTO)!!
            val table = DiningTable.resume(ledger, pair, TableRules(rule), Quality.FINE)!!
            assertEquals(rule != RepeatRule.NEVER, table.state.canSwap(0))
            assertEquals(rule == RepeatRule.ASK, table.shortage(0)?.mayRepeat == true)
            val second = table.state.wall[1]
            when (rule) {
                RepeatRule.ASK -> {
                    assertFalse(table.swap(0))
                    assertTrue(table.swap(0, true))
                }
                RepeatRule.NEVER -> assertFalse(table.swap(0, true))
                else -> assertTrue(table.swap(0))
            }
            assertEquals(second, table.state.wall[1])
            assertEquals(rule == RepeatRule.NEVER, table.state.wall[0] != second)
        }
    }

    @Test fun freeSwapCanRepeatEvenIfUnusedChoiceExistsButFillCannot() {
        val pool = menu.copy(dishes = listOf(bun, toast, toast.copy(id = "x")))
        val order = TableOrder(pool.id, pool.name, pool.meal, "午饭",
            listOf(OrderSeat("main", "主食", bun.id, bun.name), OrderSeat("main", "主食", toast.id, toast.name)))
        for (rule in RepeatRule.entries) {
            val recipe = Recipe(pool, order.plan, TableRules(rule))
            val swaps = (0..50).map { recipe.swap(order, 0, true, emptySet(), Random(it))!!.seats[0].dishId }
            assertEquals(rule == RepeatRule.FREE, toast.id in swaps)
            assertTrue("x" in swaps)
            assertFalse(bun.id in swaps)
        }
    }

    @Test fun anEmptyEditedPoolCanStillResumeAdjustAndDecideTheOriginalMeal() {
        val ledger = MealLedger(file)
        val old = DiningTable.serve(ledger, menu, plan, TableRules(), Quality.AUTO)!!
        val empty = menu.copy(dishes = emptyList())
        var request: Adjustment? = null
        val table = DiningTable.resume(ledger, empty, TableRules(), Quality.AUTO) { request = it }!!
        assertFalse(table.state.canSwap(0))
        assertFalse(table.shortage()!!.mayRepeat)
        assertFalse(table.redraw(true))
        assertNull(DiningTable.serve(ledger, empty, plan, TableRules(), Quality.AUTO, true))
        table.adjust()
        assertEquals(Adjustment(menu.id, plan), request)
        assertEquals(old.state.wall, table.state.wall)
        assertTrue(table.confirm())
        assertFalse(table.confirm())
        assertFalse(old.confirm())
        assertFalse(table.state.canSwap(0))
        assertNull(DiningTable.resume(ledger, menu, TableRules(), Quality.AUTO))
        assertTrue(table.undoConfirm())
        assertEquals(old.state.wall, table.state.wall)
        assertTrue(MealLedger(file).history().isEmpty())
    }

    @Test fun failureCannotShowANewWallAndOnlyTheLastWholeDrawCanBeUndone() {
        val ledger = MealLedger(file)
        val old = DiningTable.serve(ledger, menu, plan, TableRules(), Quality.AUTO)!!
        val next = menu.copy(dishes = listOf(bun, toast, tea))
        val table = DiningTable.resume(ledger, next, TableRules(), Quality.AUTO)!!
        val blocked = File(temp.root, "ledger.new")
        assertTrue(blocked.mkdir())
        assertFalse(table.confirm())
        assertFalse(table.redraw())
        assertFalse(table.swap(0))
        assertNull(DiningTable.serve(ledger, next, Combination(), TableRules(), Quality.AUTO))
        assertEquals(old.state.wall, table.state.wall)
        assertNull(table.stamp)
        assertTrue(blocked.delete())
        val fresh = DiningTable.serve(ledger, next, Combination(), TableRules(), Quality.AUTO)!!
        assertEquals(1, fresh.state.size)
        assertFalse(old.confirm())
        assertTrue(fresh.canRestore)
        assertTrue(fresh.restore())
        assertFalse(fresh.canRestore)
        assertEquals(old.state.wall, fresh.state.wall)
        assertTrue(fresh.swap(0))
        assertFalse(fresh.restore())
        assertTrue(fresh.redraw())
        assertTrue(fresh.restore())
        assertEquals("buns", DishCard.id(fresh.state.wall.first()))
        assertEquals("shiyun:food/buns", DishCard.face(fresh.state.wall.first())!!.foodId)
    }

    @Test fun correctedWallUsesNewNameNotOldModelAndUndoBringsBackExactPendingMeal() {
        val ledger = MealLedger(file)
        val current = menu.copy(dishes = listOf(bun, tea))
        val table = DiningTable.serve(ledger, current, plan, TableRules(), Quality.AUTO)!!
        val initial = table.state.wall
        assertTrue(table.confirm())
        val stamp = table.stamp!!
        val changed = listOf(JournalDish("主食", "饭、面", 2), JournalDish("奶茶", "甜茶", 1))
        assertTrue(ledger.correct(stamp, changed))
        assertTrue(table.refresh())
        assertEquals(listOf("饭、面", "饭、面", "甜茶"), table.state.wall.map { table.state.byId.getValue(it).title })
        assertEquals("饭、面", DishCard.title(table.state.wall.first()))
        assertTrue(table.undoConfirm())
        assertEquals(initial, table.state.wall)
        assertTrue(table.confirm())
        assertTrue(ledger.remove(table.stamp!!))
        assertFalse(table.refresh())
        assertTrue(ledger.pending(menu.id).isEmpty())
    }
}
