package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class TagEditorTest {
    private val shops = DishFacet("shop", "店铺", mapOf("a" to "西街", "b" to "东街"), single = true)
    private val menu = MealMenu("breakfast", Meal.BREAKFAST, "早市", categoriesFor(Meal.BREAKFAST),
        facets = listOf(shops))

    @Test fun choosingAndClearingWithinTheEditorProtectsOnlyTheTouchedFields() {
        val source = DishAdoption("home:food/cake", mapOf("shop" to setOf("a")), setOf("name"))
        val input = MenuDish("", "桂花糕", groups = setOf("点心"), flavors = setOf("香甜"),
            tagIds = setOf("a"), adoption = source)
        val start = EditBasket(menu, Combination()).writeDish(input)
        val changed = start.toggleDishTag("shop", "b")
        assertEquals(input.copy(tagIds = setOf("b"),
            adoption = source.copy(personal = setOf("name", "shop"))), changed.inputDish())
        val cleared = changed.toggleDishTag("shop", "b").toggleDishTag("menu.category", UNGROUPED)
        val dish = cleared.inputDish()
        assertTrue(dish.tagIds.isEmpty())
        assertTrue(dish.groups.isEmpty())
        assertEquals(setOf("name", "shop", "menu.category"), dish.adoption!!.personal)
        assertEquals(setOf("香甜"), dish.flavors)
        assertEquals("桂花糕", cleared.writing)
        assertTrue(cleared.menu.dishes.isEmpty())
        assertEquals(start, start.toggleDishTag("shop", "not-a-tag"))
    }

    @Test fun inlineCreationSelectsTheNewTagInTheInputOnlyAndNeverDuplicatesAHiddenGroup() {
        val draft = EditBasket(menu, Combination(), writing = "豆浆")
        val withGroup = draft.addDishGroup("  温度  ")!!
        val temp = withGroup.menu.tagFacets().single { it.name == "温度" }
        assertNull(withGroup.addDishGroup("温度"))
        assertNull(withGroup.addDishGroup(" \u200d "))
        val withTag = withGroup.addDishTag(temp.id, "  常温 ")!!
        val id = withTag.menu.tagFacets().single { it.id == temp.id }.tags.keys.single()
        assertEquals(setOf(id), withTag.inputDish().tagIds)
        assertNull(withTag.addDishTag(temp.id, "常温"))
        assertNull(withTag.addDishTag(temp.id, "　"))
        val withCategory = withTag.addDishTag("menu.category", "豆饮")!!
        val category = withCategory.menu.categories.single { it.name == "豆饮" }
        assertEquals(setOf(category.id), withCategory.inputDish().groups)
        assertEquals(setOf(id), withCategory.inputDish().tagIds)
        assertNull(withCategory.addDishTag("menu.category", UNGROUPED))
        assertEquals("豆浆", withCategory.inputDish().name)
        assertEquals(setOf(temp.id, "menu.category"), withCategory.inputDish().adoption!!.personal)
        assertTrue(withCategory.menu.dishes.isEmpty())
        val hidden = draft.copy(menu = menu.copy(facets = listOf(shops.copy(enabled = false))))
        assertNull(hidden.addDishGroup("店铺"))
        assertNull(hidden.addDishTag("shop", "北街"))
        assertEquals(hidden, hidden.toggleDishTag("shop", "a"))
        assertTrue(hidden.enableDishGroup("shop").menu.tagFacets().single { it.id == "shop" }.enabled)
    }

    @Test fun selectingAReusableCategoryBringsItsStableIdToThisMenu() {
        val category = DishFacet("menu.category", "类别", mapOf("vegetables" to "配菜"), draw = true)
        val draft = EditBasket(menu.copy(facets = listOf(category, shops)), Combination())
        val expanded = draft.addDishGroup("辣度")!!
        assertNull(expanded.addDishTag(category.id, "配菜"))
        val result = expanded.toggleDishTag(category.id, "vegetables")
        assertEquals(listOf(MenuCategory("vegetables", "配菜")), result.menu.categories.filter { it.name == "配菜" })
        assertEquals(setOf("vegetables"), result.inputDish().groups)
    }
}
