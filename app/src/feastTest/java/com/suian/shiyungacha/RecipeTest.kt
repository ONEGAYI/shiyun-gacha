package com.suian.shiyungacha

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class RecipeTest {
    private val rice = MenuDish("rice", "饭", groups = setOf("主食"))
    private val tofu = MenuDish("tofu", "豆腐脑", groups = setOf("主食", "点心"))
    private val soy = MenuDish("soy_milk", "豆浆", "soy_milk", setOf("饮品"))
    private val menu = MealMenu("early", Meal.BREAKFAST, "早点",
        listOf("主食", "点心", "饮品", "未分类").map { MenuCategory(it, it) }, listOf(rice, tofu, soy))
    private val daily = Combination("日常", mapOf("主食" to 1, "点心" to 1, "饮品" to 1))

    @Test fun noPlanUsesTheWholeSavedPoolOnceIncludingHandwriting() {
        val noodles = MenuDish("1", "小面、微辣:葱，🥟")
        val current = menu.copy(dishes = menu.dishes + noodles)
        val recipe = Recipe(current, Combination(), TableRules())
        val ids = (0..99).map {
            recipe.draw(random = Random(it))!!.seats.single().dishId
        }
        assertEquals(current.dishes.map { it.id }.toSet(), ids.toSet())
        val plain = Recipe(current, Combination(counts = mapOf("未分类" to 1)), TableRules())
        assertEquals(noodles.name, plain.draw()!!.seats.single().name)
        val empty = Recipe(menu.copy(dishes = emptyList()), Combination(), TableRules())
        assertNull(empty.draw(true))
        assertFalse(empty.shortage(false)!!.mayRepeat)
    }

    @Test fun shortageReportsActualDeficitAndOffersAFeasiblePlanWithoutEatingASeed() {
        val large = Combination("周末", mapOf("主食" to 3, "点心" to 1, "饮品" to 1))
        val recipe = Recipe(menu, large, TableRules())
        val gap = recipe.shortage(false)!!
        assertTrue(gap.message, gap.message.contains("2") && gap.message.contains("主食"))
        assertTrue(gap.mayRepeat)
        assertEquals(daily.counts, gap.suggested)
        assertNull(recipe.draw())
        assertNull(recipe.shortage(true))
        val next = Recipe(menu, large.copy(counts = gap.suggested!!), TableRules())
        val seed = 17
        val before = next.draw(random = Random(seed))!!.seats
        assertNull(next.shortage(false))
        assertEquals(before, next.draw(random = Random(seed))!!.seats)
        assertEquals(listOf(rice.id, tofu.id, soy.id), before.map { it.dishId })
    }

    @Test fun missingGroupsAreNeverBorrowedAndCrossGroupDuplicatesRequireConsent() {
        val only = menu.copy(dishes = listOf(tofu, soy))
        for (rule in RepeatRule.entries) {
            val settings = TableRules(rule)
            val impossible = Recipe(menu.copy(dishes = listOf(rice, soy)), daily, settings)
            assertFalse(impossible.shortage(true)!!.mayRepeat)
            assertNull(impossible.draw(true))
            val duplicates = Recipe(only, daily, settings)
            assertEquals(rule == RepeatRule.ASK, duplicates.shortage(false)?.mayRepeat == true)
            assertEquals(rule in listOf(RepeatRule.ASK, RepeatRule.NEVER), duplicates.draw() == null)
            assertEquals(rule == RepeatRule.NEVER, duplicates.draw(true) == null)
        }
    }

    @Test fun extraPermissionIsNotFreeRepeatAndSameTitlesAreDifferentDishes() {
        val same = menu.copy(dishes = listOf(rice, rice.copy(id = "rice2")))
        val double = Combination(counts = mapOf("主食" to 2))
        for (rule in RepeatRule.entries) {
            val recipe = Recipe(same, double, TableRules(rule))
            val sizes = (0..63).map { seed ->
                recipe.draw(true, random = Random(seed))!!.seats.distinctBy { it.dishId }.size
            }
            assertEquals(rule == RepeatRule.FREE, 1 in sizes)
            assertTrue(2 in sizes)
        }
        val huge = Recipe(same, Combination(counts = mapOf("主食" to 256)), TableRules(RepeatRule.FILL))
        val wall = huge.draw()!!.seats
        assertEquals(256, wall.size)
        assertEquals(2, wall.distinctBy { it.dishId }.size)
    }

    @Test fun weightingIsRelativeAndNeverEliminatesTheOnlyChoice() {
        val plan = Combination(counts = mapOf("主食" to 1))
        val recipe = Recipe(menu, plan, TableRules(recent = true, reduction = 50))
        val random = Random(81)
        val hits = (1..3000).count {
            recipe.draw(recent = setOf("rice"), random = random)!!.seats.single().dishId == "rice"
        }
        assertTrue("权重 1:2，实际命中 $hits", hits in 890..1110)
        val single = Recipe(menu.copy(dishes = listOf(rice)), plan, TableRules(recent = true, reduction = 100))
        assertEquals("rice", single.draw(recent = setOf("rice"))!!.seats.single().dishId)
    }
}
