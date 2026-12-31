package com.suian.shiyungacha

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class BudgetRecipeTest {
    private val menu = MealMenu("lunch", Meal.LUNCH, "午餐",
        listOf(MenuCategory("main", "主食"), MenuCategory("drink", "饮品")))
    private val lunch = Combination("工作餐", mapOf("main" to 1, "drink" to 1), budgetFen = 1500L)
    private val beef = MenuDish("beef", "牛肉面", groups = setOf("main"), priceFen = 1300L)
    private val tea = MenuDish("tea", "茶", groups = setOf("drink"), priceFen = 200L)

    @Test fun explainsTheMinimumForTheWholeMealAndNeverSilentlyDropsASeat() {
        val current = menu.copy(dishes = listOf(beef, tea))
        val recipe = Recipe(current, lunch.copy(budgetFen = 1400L), TableRules())
        val gap = requireNotNull(recipe.shortage(false))
        assertFalse(gap.needsPricing)
        assertFalse(gap.mayRepeat)
        assertTrue(gap.message, formatFen(1500) in gap.message && formatFen(100) in gap.message)
        assertNull(recipe.draw(allowRepeat = true, random = Random(7)))
    }

    @Test fun aCeilingDoesNotForceTheCheapestTableOrTheClosestSpend() {
        val dumpling = beef.copy(id = "dumpling", name = "馄饨", priceFen = 900)
        val soy = tea.copy(id = "soy", name = "豆浆", priceFen = 300)
        val recipe = Recipe(menu.copy(dishes = listOf(beef, dumpling, tea, soy)), lunch, TableRules())
        val totals = (0..80).map { seed -> recipe.draw(random = Random(seed))!!.estimatedFen }.toSet()
        assertEquals(setOf(1100L, 1200L, 1500L), totals)
        val order = Recipe(menu.copy(dishes = listOf(beef, tea)), lunch, TableRules())
            .draw(random = Random(6))!!
        assertTrue(recipe.alternatives(order, 1, true).isEmpty())
        assertNull(recipe.swap(order, 1, true, emptySet(), Random(6)))
    }

    @Test fun anUnpricedAlternativePreventsClaimingTheKnownMinimumForTheEntireMenu() {
        val unknown = beef.copy(id = "unknown", name = "馄饨", priceFen = null)
        val plan = lunch.copy(budgetFen = 1400)
        val current = menu.copy(dishes = listOf(beef, unknown, tea))
        val recipe = Recipe(current, plan, TableRules())
        val gap = requireNotNull(recipe.shortage(false))
        assertTrue(gap.needsPricing)
        assertFalse(gap.mayRepeat)
        assertFalse(gap.message, "至少" in gap.message)
        assertNull(recipe.draw(true, random = Random(9)))
        val blank = Recipe(current.copy(dishes = listOf(unknown)), plan, TableRules()).shortage(false)!!
        assertFalse(blank.needsPricing)
        assertTrue(blank.message, "饮品" in blank.message)
        val plain = Recipe(menu.copy(dishes = listOf(beef, tea)), lunch.copy(budgetFen = null), TableRules())
        assertEquals(1500L, plain.draw(random = Random(6))!!.estimatedFen)
    }

    @Test fun theTotalMustNotWrapAroundEvenWhenEachIndividualPriceFits() {
        val current = menu.copy(dishes = listOf(beef.copy(priceFen = Long.MAX_VALUE), tea))
        val recipe = Recipe(current, lunch.copy(budgetFen = Long.MAX_VALUE), TableRules())
        assertNotNull(recipe.shortage(false))
        assertNull(recipe.draw(true, random = Random(0)))
    }

    @Test fun aLargeRepeatedRowKeepsAllTheDistinctDishesThatFit() {
        val dishes = List(512) { beef.copy(id = "n$it", name = "第${it}种面", priceFen = it.toLong()) }
        val plan = Combination(counts = mapOf("main" to 256), budgetFen = 12720)
        val recipe = Recipe(menu.copy(dishes = dishes), plan, TableRules(RepeatRule.FILL))
        val order = recipe.draw(random = Random(17))!!
        assertEquals(256, order.seats.size)
        assertEquals(160, order.seats.distinctBy { it.dishId }.size) // 0 + 1 + … + 159
        assertEquals(12720L, order.estimatedFen)
    }
}
