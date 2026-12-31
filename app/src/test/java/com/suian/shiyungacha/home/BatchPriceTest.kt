package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class BatchPriceTest {
    private val soy = MenuDish("s", "豆浆", groups = setOf("饮品"), variants = listOf(
        DishVariant("one", setOf("cold")),
        DishVariant("two", setOf("hot"), 0L),
    ), defaultVariantId = "two")
    private val tea = MenuDish("t", "茶", groups = setOf("饮品"), priceFen = 200L)
    private val egg = MenuDish("e", "茶叶蛋", groups = setOf("蛋品"))
    private val menu = MealMenu("m", Meal.BREAKFAST, "上班", categoriesFor(Meal.BREAKFAST),
        listOf(soy, tea, egg), facets = listOf(
            DishFacet("temp", "温度", mapOf("cold" to "冰", "hot" to "热")),
        ))

    @Test fun aMissingPriceAndAllRequestedTagsMustBelongToTheSameServing() {
        assertEquals(listOf(soy, egg), menu.priceRows(emptySet(), unpriced = true))
        assertEquals(listOf(soy), menu.priceRows(setOf("饮品", "cold"), unpriced = true))
        assertTrue(menu.priceRows(setOf("hot"), unpriced = true).isEmpty())
        assertTrue(menu.priceRows(setOf("hot", "cold"), unpriced = false).isEmpty())
        assertEquals(listOf(soy, tea), menu.priceRows(setOf("饮品"), unpriced = false))
    }

    @Test fun onePriceForSelectedDishesSurvivesResumingBothPendingEdits() {
        val draft = EditBasket(menu, Combination()).writeDish(soy).typeDishName("浓豆浆")
            .writeDish(tea).typeDishName("红茶")
        val changed = requireNotNull(draft.withBatchPrices(mapOf("s" to "3.25", "t" to "3.25")))
        assertEquals(listOf(soy.copy(priceFen = 325L), tea.copy(priceFen = 325L), egg), changed.menu.dishes)
        assertEquals(tea.copy(name = "红茶", priceFen = 325L), changed.inputDish())
        val resumed = requireNotNull(changed.acceptDish())
        assertEquals(soy.copy(name = "浓豆浆", priceFen = 325L), resumed.inputDish())
        assertEquals(listOf(325L, 325L, null), requireNotNull(resumed.acceptDish()).menu.dishes.map { it.priceFen })
        assertEquals(listOf(egg), changed.menu.priceRows(emptySet(), unpriced = true))
    }

    @Test fun clearingOnlyOneUnfinishedPriceKeepsItsVariantAndTheOtherDishInputAfterReopening() {
        val draft = EditBasket(menu, Combination()).writeDish(soy)
            .typeDishPrice("1.").typeDishPrice("4.", "one")
            .writeDish(tea).typeDishPrice("2.")
        val changed = requireNotNull(draft.withBatchPrices(mapOf("s" to "")))
        val resumed = MenuCodec.decode(MenuCodec.encode(FamilyLobby().edit(changed))).latestDraft!!
        assertEquals("2.", resumed.dishInput().priceText())
        val pending = resumed.clearInput().dishInput()
        assertEquals("", pending.priceText())
        assertEquals("4.", pending.priceText("one"))
    }

    @Test fun differentRowPricesDistinguishFreeBlankAndInvalid() {
        val draft = EditBasket(menu, Combination())
        val changed = requireNotNull(draft.withBatchPrices(mapOf("s" to "0", "t" to "", "e" to "1.09")))
        assertEquals(listOf(0L, null, 109L), changed.menu.dishes.map { it.priceFen })
        assertEquals(listOf(tea.copy(priceFen = null)), changed.menu.priceRows(emptySet(), unpriced = true))
        for (invalid in listOf("-1", "2.718", "999999999999999999999", "abc")) {
            assertNull(draft.withBatchPrices(mapOf("s" to "0", "t" to invalid)))
        }
    }
}
