package com.suian.shiyungacha

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

/** 测试只枚举小菜单的实售组合；不借用抽取器的筛选、定价和匹配方法。 */
class BudgetOracleTest {
    private data class Offer(val dish: String, val group: String, val shop: String, val price: Long) {
        val id = "$dish-$group-$shop"
    }
    private val shops = listOf("a", "b")
    private val groups = listOf("rice", "soup", "tea")
    private val random = Random(731)

    @Test fun checkThreeSeatTablesAgainstEnumerationIncludingCrossGroupDishIdentity() {
        repeat(24) { sample ->
            val offers = buildList {
                for (group in groups) for (shop in shops) for (dish in 0..3) {
                    if (random.nextBoolean()) add(Offer("d$dish", group, shop, random.nextLong(1, 501)))
                }
            }
            val dishes = offers.groupBy { it.dish }.map { (id, variants) ->
                MenuDish(id, id, variants = variants.map {
                    DishVariant(it.id, setOf(it.group, it.shop), it.price)
                })
            }
            val menu = MealMenu("pool", Meal.LUNCH, "同店", groups.map { MenuCategory(it, it) }, dishes,
                facets = listOf(DishFacet("store", "店铺", shops.associateWith { it }, draw = true)))
            val all = buildList {
                for (a in offers.filter { it.group == "rice" })
                    for (b in offers.filter { it.group == "soup" && it.shop == a.shop })
                        for (c in offers.filter { it.group == "tea" && it.shop == a.shop })
                            add(listOf(a, b, c))
            }
            fun List<Offer>.cost() = sumOf { it.price }
            fun List<Offer>.kinds() = distinctBy { it.dish }.size
            val minimum = all.minOfOrNull { it.cost() }
            val strict = all.filter { it.kinds() == 3 }.minOfOrNull { it.cost() }
            val caps = listOfNotNull(0L, minimum?.minus(1), minimum, strict?.minus(1), strict, 1500L)
            for (cap in caps.distinct()) for (rule in RepeatRule.entries) {
                val plan = Combination(counts = groups.associateWith { 1 }, sameFacet = "store", budgetFen = cap)
                val recipe = Recipe(menu, plan, TableRules(rule))
                val affordable = all.filter { it.cost() <= cap }
                val best = affordable.maxOfOrNull { it.kinds() }
                for (allow in listOf(false, true)) {
                    val context = "sample=$sample limit=$cap rule=$rule allow=$allow"
                    val unique = rule == RepeatRule.NEVER || (rule == RepeatRule.ASK && !allow)
                    val possible = affordable.filter {
                        when {
                            unique -> it.kinds() == 3
                            rule == RepeatRule.FREE -> true
                            else -> it.kinds() == best
                        }
                    }
                    val gap = recipe.shortage(allow)
                    assertEquals(context, possible.isEmpty(), gap != null)
                    val order = recipe.draw(allow, random = random)
                    assertEquals(context, possible.isEmpty(), order == null)
                    if (order != null) {
                        val ids = order.seats.map { it.variantId }
                        val picked = possible.singleOrNull { row -> row.map { it.id } == ids }
                        assertNotNull("$context $ids", picked)
                        assertEquals(context, picked!!.cost(), order.estimatedFen)
                        assertEquals(context, listOf(picked.first().shop),
                            order.seats.map { it.sharedTags.single() }.distinct())
                    } else {
                        val missing = requireNotNull(gap)
                        val ask = rule == RepeatRule.ASK && !allow && affordable.isNotEmpty()
                        assertEquals(context, ask, missing.mayRepeat)
                        val floor = if (unique) strict else minimum
                        if (!ask && floor != null) {
                            assertTrue("$context ${missing.message}", formatFen(floor) in missing.message &&
                                formatFen(floor - cap) in missing.message)
                        }
                    }
                }
            }
        }
    }
}
