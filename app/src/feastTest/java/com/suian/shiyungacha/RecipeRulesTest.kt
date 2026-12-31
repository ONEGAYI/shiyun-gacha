package com.suian.shiyungacha

import java.io.File
import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class RecipeRulesTest {
    @get:Rule val temp = TemporaryFolder()
    private val store = DishFacet("shop", "店铺", mapOf("a" to "北门", "b" to "南门", "c" to "西门"), draw = true)
    private val options = DishFacet("service", "供应", mapOf("delivery" to "外送", "lunch" to "午市",
        "dinner" to "晚市", "closed" to "售罄", "hot" to "热", "cold" to "冷"), draw = true)
    private val flavor = DishFacet(PickerAxis.FLAVOR.id, "口味", PickerAxis.FLAVOR.legacy, draw = true)
    private val menu = MealMenu("family", Meal.LUNCH, "附近",
        listOf(MenuCategory("main", "主食"), MenuCategory("drink", "饮品")),
        facets = listOf(store, options, flavor))

    private fun dish(id: String, group: String, vararg tags: String) =
        MenuDish(id, id, groups = setOf(group), tagIds = tags.toSet())

    private val lunch = Combination("同店午餐", mapOf("meal" to 1, "drink" to 1),
        parts = mapOf("meal" to TagRule(all = setOf("main"))), sameFacet = store.id)

    @Test fun eachDishMustPassBothTheWholeAndItsOwnRowIncludingNegativeClauses() {
        val whole = TagRule(setOf("delivery"), setOf("lunch", "dinner"), setOf("closed"))
        val part = TagRule(setOf("shiyun:tag/light"), setOf("hot", "cold"), setOf("drink"))
        val plan = Combination("外送", mapOf("custom" to 1, "drink" to 1), whole, mapOf("custom" to part))
        fun rice(id: String, vararg tags: String) = dish(id, "main", *tags).copy(flavors = setOf("清淡"))
        val current = menu.copy(dishes = listOf(
            rice("堂食", "hot", "dinner"), rice("早市", "hot", "delivery"),
            rice("卖完", "hot", "delivery", "lunch", "closed"), rice("未标温度", "delivery", "lunch"),
            dish("未标口味", "main", "hot", "delivery", "lunch"),
            rice("米饭", "hot", "delivery", "lunch"),
            dish("凉茶", "drink", "cold", "delivery", "dinner").copy(flavors = setOf("清淡")),
            dish("无外送", "drink", "dinner")
        ))
        val recipe = Recipe(current, plan, TableRules(RepeatRule.FREE))
        assertNull(recipe.shortage(false))
        repeat(20) {
            val order = recipe.draw(random = Random(it))!!
            assertEquals(listOf("米饭", "凉茶"), order.seats.map { seat -> seat.dishId })
            assertEquals(listOf("清淡 · 热或冷 · 不含饮品", "饮品"), order.seats.map { seat -> seat.category })
            assertEquals(plan, order.plan)
        }
    }

    @Test fun oneRealTagMustCoverAllSeatsNotMerelyEachPair() {
        val current = menu.copy(dishes = listOf(dish("饭", "main", "a", "b"),
            dish("水", "drink", "a", "c"), dish("甜品", "main", "b", "c", "cold"),
            dish("没标店的冰淇淋", "main", "cold"), dish("旧标签", "drink", "deleted-shop")))
        val plan = lunch.copy(counts = lunch.counts + ("dessert" to 1),
            parts = lunch.parts + ("dessert" to TagRule(all = setOf("cold"))) +
                ("meal" to TagRule(all = setOf("main"), none = setOf("cold"))))
        for (mode in RepeatRule.entries) {
            val rules = TableRules(mode)
            val recipe = Recipe(current, plan, rules)
            val gap = recipe.shortage(false)!!
            assertTrue(gap.message, "店铺" in gap.message)
            assertFalse(gap.mayRepeat)
            assertNull(recipe.draw(true))
            val counts = gap.suggested!!
            assertEquals(2, counts.values.sum())
            val reduced = plan.copy(counts = counts, parts = plan.parts.filterKeys { it in counts })
            assertNotNull(Recipe(current, reduced, rules).draw())
        }
    }

    @Test fun chooseACompleteStoreAndKeepMaximumDistinctDishesAcrossOverlappingRows() {
        val dual = dish("套餐", "main", "a").copy(groups = setOf("main", "drink"))
        val current = menu.copy(dishes = listOf(
            dual, dual.copy(id = "店内套餐", name = "店内套餐", tagIds = setOf("b")),
            dish("饭", "main", "b"), dish("孤立饮料", "drink", "c")))
        for (mode in listOf(RepeatRule.ASK, RepeatRule.NEVER, RepeatRule.FILL)) {
            val recipe = Recipe(current, lunch, TableRules(mode))
            assertNull(recipe.shortage(false))
            repeat(24) {
                val order = recipe.draw(allowRepeat = true, random = Random(it))!!
                assertEquals(listOf("饭", "店内套餐"), order.seats.map { seat -> seat.dishId })
            }
        }
        val sparse = current.copy(dishes = listOf(dual, dish("另一店的茶", "drink", "b")))
        for (mode in RepeatRule.entries) {
            val recipe = Recipe(sparse, lunch, TableRules(mode))
            assertEquals(mode == RepeatRule.ASK, recipe.shortage(false)?.mayRepeat == true)
            assertEquals(mode in listOf(RepeatRule.ASK, RepeatRule.NEVER), recipe.draw() == null)
            if (mode == RepeatRule.NEVER) assertNull(recipe.draw(true))
            else assertEquals(listOf("套餐", "套餐"), recipe.draw(true)!!.seats.map { it.name })
        }
    }

    @Test fun anExtraShopForTheSameDishDoesNotChangeTheDrawIfTheSameTablesArePossible() {
        val rice = dish("饭", "main", "a")
        val noodles = dish("面", "main", "a")
        val tea = dish("茶", "drink", "a", "b")
        val original = menu.copy(dishes = listOf(rice, noodles, tea))
        // 南门也卖饭后，仍只有「饭＋茶」和「面＋茶」两桌。茶不能先替饭抽一次店。
        val extra = menu.copy(dishes = listOf(rice.copy(tagIds = setOf("a", "b")), noodles, tea))
        for (rule in RepeatRule.entries) for (recent in listOf(false, true)) {
            val rules = TableRules(rule, recent = recent)
            val before = Recipe(original, lunch, rules)
            val after = Recipe(extra, lunch, rules)
            repeat(32) { seed ->
                fun draw(recipe: Recipe) = recipe.draw(recent = setOf("饭"), random = Random(seed))!!
                    .seats.map { it.dishId }
                assertEquals("$rule recent=$recent seed=$seed", draw(before), draw(after))
            }
        }
    }

    @Test fun wholeOnlyAndAnyNumberOfFreeSeatsStillNeedARealSharedValue() {
        val recent = dish("饭", "main", "a", "b", "delivery")
        val fresh = dish("水", "drink", "c", "delivery")
        val current = menu.copy(dishes = listOf(recent, fresh, dish("无店", "main", "delivery"),
            dish("不送", "drink", "a"), dish("店已删除", "main", "delivery", "gone")))
        val single = Combination(whole = TagRule(all = setOf("delivery")), sameFacet = store.id)
        val recipe = Recipe(current, single, TableRules(recent = true))
        val random = Random(43)
        val ids = List(3000) {
            recipe.draw(recent = setOf("饭"), random = random)!!.seats.single().dishId
        }
        assertEquals(setOf("饭", "水"), ids.toSet())
        assertTrue("一家有两种门店标签也只算一道菜", ids.count { it == "饭" } in 890..1110)
        val two = single.copy(counts = mapOf("row" to 2), parts = mapOf("row" to TagRule()))
        val sparse = Recipe(current, two, TableRules())
        assertTrue(sparse.shortage(false)!!.mayRepeat)
        assertEquals(1, sparse.draw(true)!!.seats.distinctBy { it.dishId }.size)
        val untagged = menu.copy(dishes = listOf(MenuDish("pen", "手写")))
        for (plan in listOf(single.copy(whole = TagRule()), Combination(sameFacet = PickerAxis.GROUP.id),
                Combination(whole = TagRule(any = setOf("delivery"))),
                Combination(whole = TagRule(none = setOf("gone"))), Combination(sameFacet = "gone"))) {
            val missing = Recipe(untagged, plan, TableRules())
            assertFalse(missing.shortage(true)!!.mayRepeat)
            assertNull(missing.draw(true))
        }
    }

    @Test fun resumeAndSwapKeepTheOtherSeatsShopThenRedrawUsesTheOriginalIntentOnTheLatestMenu() {
        val file = File(temp.root, "dining.json")
        val plan = lunch.copy(whole = TagRule(all = setOf("delivery")))
        val rules = TableRules()
        val tea = dish("茶", "drink", "a", "delivery")
        val menuA = menu.copy(dishes = listOf(dish("饭", "main", "a", "delivery"), tea))
        val first = DiningTable.serve(MealLedger(file), menuA, plan, rules, Quality.AUTO)!!
        val menuB = menu.copy(dishes = listOf(
            dish("南门面", "main", "b", "delivery"), dish("堂食面", "main", "a"),
            tea.copy(name = "南门茶", tagIds = setOf("b", "delivery"))))
        val noSwap = DiningTable.resume(MealLedger(file), menuB, rules, Quality.AUTO)!!
        assertFalse(noSwap.state.canSwap(0))
        assertFalse(noSwap.swap(0, true))
        assertEquals(first.state.wall, noSwap.state.wall)
        val current = menuB.copy(dishes = menuB.dishes + dish("北门面", "main", "a", "delivery"))
        val resumed = DiningTable.resume(MealLedger(file), current, rules, Quality.AUTO)!!
        assertTrue(resumed.swap(0))
        val ledger = MealLedger(file)
        assertEquals(listOf("北门面", "茶"), ledger.pending(menu.id))
        assertEquals(plan, ledger.order(menu.id)!!.plan)
        var request: Adjustment? = null
        val again = DiningTable.resume(ledger, current, rules, Quality.AUTO) { request = it }!!
        again.adjust()
        assertEquals(Adjustment(menu.id, plan), request)
        assertTrue(again.redraw())
        assertEquals(listOf("南门面", "南门茶"), ledger.pending(menu.id))
        assertTrue(again.restore())
        assertTrue(again.confirm())
        val saved = MealLedger(file).record(again.stamp!!)!!
        assertEquals(plan, saved.order!!.plan)
        assertEquals(listOf(JournalDish("主食", "北门面", 1), JournalDish("饮品", "茶", 1)), saved.dishes)
    }
}
