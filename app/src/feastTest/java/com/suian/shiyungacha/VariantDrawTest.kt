package com.suian.shiyungacha

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class VariantDrawTest {
    private val shop = DishFacet("shop", "店铺", mapOf("a" to "食堂", "b" to "楼下"), draw = true)
    private val choice = DishFacet("choice", "供应", mapOf(
        "small" to "小份", "large" to "大份", "cold" to "冰", "hot" to "热", "delivery" to "外送"
    ), draw = true)
    private val menu = MealMenu("home", Meal.LUNCH, "附近",
        listOf(MenuCategory("main", "主食"), MenuCategory("drink", "饮品")), facets = listOf(shop, choice))
    private val noodles = MenuDish("n", "牛肉面", groups = setOf("main"), variants = listOf(
        DishVariant("s", setOf("small", "a"), 900),
        DishVariant("l", setOf("large", "b"), 1500),
        DishVariant("d", setOf("large", "b", "delivery"), 1700)
    ), defaultVariantId = "l")
    private val soy = MenuDish("soy", "豆浆", groups = setOf("drink"), variants = listOf(
        DishVariant("ice", setOf("cold")), DishVariant("warm", setOf("hot"))
    ))

    @Test fun commonConditionsBudgetAndAutomaticMatchingDoNotChangeTheDefault() {
        val main = Combination(counts = mapOf("main" to 1), budgetFen = 1000)
        fun recipe(plan: Combination, dish: MenuDish = noodles) =
            Recipe(menu.copy(dishes = listOf(dish)), plan, TableRules())
        val gap = requireNotNull(recipe(main).shortage(false))
        assertTrue(gap.message, formatFen(1500) in gap.message && formatFen(500) in gap.message)
        assertNull(recipe(main).draw(random = Random(12)))
        val small = main.copy(whole = TagRule(all = setOf("small")))
        assertEquals("s", recipe(small).draw(random = Random(12))!!.seats.single().variantId)
        val unstarred = noodles.copy(defaultVariantId = null)
        assertEquals("s", recipe(main, unstarred).draw(random = Random(12))!!.seats.single().variantId)
        val invented = main.copy(whole = TagRule(all = setOf("a", "delivery")), budgetFen = null)
        assertNull(recipe(invented, unstarred).draw(random = Random(12)))
        val lunch = main.copy(counts = main.counts + ("drink" to 1), sameFacet = "shop", budgetFen = null)
        val current = menu.copy(dishes = listOf(noodles, soy.copy(tagIds = setOf("a"))))
        assertNull(Recipe(current, lunch, TableRules()).draw(random = Random(12)))
    }

    @Test fun missingPriceIsNotFreeAndTwoVariantsCannotSatisfyANoRepeatPlan() {
        val current = menu.copy(dishes = listOf(soy))
        val two = Combination(counts = mapOf("drink" to 2))
        val noRepeats = Recipe(current, two, TableRules(RepeatRule.NEVER))
        assertNull(noRepeats.draw(true, random = Random(8)))
        val ask = Recipe(current, two, TableRules())
        assertTrue(ask.shortage(false)!!.mayRepeat)
        assertNull(ask.draw(true, random = Random(8))!!.estimatedFen)
        val cap = two.copy(budgetFen = 0)
        val missing = Recipe(current, cap, TableRules()).shortage(false)!!
        assertTrue(missing.needsPricing)
        assertFalse(missing.mayRepeat)

        val priced = soy.copy(priceFen = 300, variants = listOf(
            soy.variants.first(), soy.variants.last().copy(priceFen = 0)))
        fun draw(plan: Combination) = Recipe(current.copy(dishes = listOf(priced)), plan,
            TableRules(RepeatRule.FILL)).draw(random = Random(8))
        val free = draw(cap)!!
        assertEquals(listOf("warm", "warm"), free.seats.map { it.variantId })
        assertEquals(0L, free.estimatedFen)
        val cold = two.copy(whole = TagRule(all = setOf("cold")))
        assertEquals(600L, draw(cold)!!.estimatedFen)
        assertNull(draw(cold.copy(budgetFen = 599)))
    }

    @Test fun extraRowsAndAnExtraShopDoNotBuyAnotherTicketOrAvoidRecentReduction() {
        val drink = soy.copy(tagIds = setOf("a"), priceFen = 200)
        val tea = MenuDish("tea", "茶", groups = setOf("drink"), tagIds = setOf("a"), priceFen = 200)
        val more = drink.copy(variants = drink.variants + DishVariant("away", setOf("b", "delivery")))
        val plan = Combination(sameFacet = "shop", budgetFen = 200)
        fun recipe(dish: MenuDish) = Recipe(menu.copy(dishes = listOf(dish, tea)), plan,
            TableRules(recent = true, reduction = 50))
        val before = recipe(drink)
        val after = recipe(more)
        fun pick(recipe: Recipe, random: Random) =
            recipe.draw(recent = setOf("soy"), random = random)!!.seats.single().dishId
        repeat(48) { seed -> assertEquals(pick(before, Random(seed)), pick(after, Random(seed))) }
        val random = Random(58)
        val hits = (1..1500).count { pick(after, random) == "soy" }
        assertTrue("近期豆浆和茶的权重为 1:2，实际抽到豆浆 $hits 次", hits in 420..580)
    }

    @Test fun swapsKeepRealShopAndPriceSnapshotsButRedrawReadsTheCurrentMenu() {
        val lunch = Combination(counts = mapOf("main" to 1, "drink" to 1), sameFacet = "shop", budgetFen = 1200)
        val main = noodles.copy(defaultVariantId = "s")
        val drink = soy.copy(priceFen = 200, defaultVariantId = "ice", variants = listOf(
            DishVariant("ice", setOf("cold", "a")), DishVariant("warm", setOf("hot", "a"), 300,
                VariantAppearance(photo = "hot.jpg")), DishVariant("far", setOf("hot", "b"), 0),
            DishVariant("extra", setOf("hot", "a", "delivery"), 301)
        ))
        fun recipe(vararg dishes: MenuDish) =
            Recipe(menu.copy(dishes = dishes.toList()), lunch, TableRules())
        val first = recipe(main, drink).draw(random = Random(4))!!
        assertEquals(listOf("s", "ice"), first.seats.map { it.variantId })
        val now = main.copy(variants = listOf(DishVariant("s", setOf("small", "b"), 1000)))
        val tea = MenuDish("t", "茶", groups = setOf("drink"), tagIds = setOf("a"), priceFen = 290)
        val later = recipe(now, drink, tea, tea.copy(id = "over", name = "大杯茶", priceFen = 301),
            tea.copy(id = "free", name = "凉水", tagIds = setOf("b"), priceFen = 0))
        assertTrue(later.canChangeVariant(first, 1))
        val changed = later.changeVariant(first, 1, Random(1))!!
        assertEquals(first.seats[0], changed.seats[0])
        assertEquals("soy", changed.seats[1].dishId)
        assertEquals("warm", changed.seats[1].variantId)
        assertTrue("热" in changed.seats[1].variantLabel!!)
        assertEquals("hot.jpg", changed.seats[1].photo)
        assertEquals(1200L, changed.estimatedFen)
        assertEquals(listOf("t"), later.alternatives(first, 1, true))
        val swapped = later.swap(first, 1, false, emptySet(), Random(9))!!
        assertEquals(first.seats[0], swapped.seats[0])
        assertEquals(1190L, swapped.estimatedFen)
        assertFalse(later.canChangeVariant(swapped, 1))
        assertNull(later.changeVariant(swapped, 1, Random(1)))
        val redraw = later.draw(random = Random(3))!!
        assertEquals(listOf("n", "free"), redraw.seats.map { it.dishId })
        assertEquals(1000L, redraw.estimatedFen)
    }

    @Test fun switchingVariantsIsExplicitButCannotOverrideTheRequestedConditions() {
        val current = menu.copy(dishes = listOf(soy))
        val recipe = Recipe(current, Combination(), TableRules())
        val order = recipe.draw(random = Random(7))!!
        assertTrue(recipe.alternatives(order, 0, true).isEmpty())
        val changed = recipe.changeVariant(order, 0, Random(1))!!
        assertNotEquals(order.seats.single().variantId, changed.seats.single().variantId)
        assertNull(changed.estimatedFen)
        val onlyCold = Recipe(current, Combination(whole = TagRule(none = setOf("hot"))), TableRules())
        val cold = onlyCold.draw(random = Random(7))!!
        assertFalse(onlyCold.canChangeVariant(cold, 0))
        assertNull(onlyCold.changeVariant(cold, 0, Random(1)))
    }
}
