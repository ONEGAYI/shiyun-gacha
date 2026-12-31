package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class TagSectionsTest {
    private val menu = MealMenu("m", Meal.BREAKFAST, "赶车",
        listOf(MenuCategory("bun", "主食"), MenuCategory("egg", "蛋品")))
    private val groups = listOf(
        DishFacet(PickerAxis.GROUP.id, "类别", linkedMapOf("fish" to "水产", "egg" to "蛋品",
            "steak" to "主菜", "bun" to "主食")),
        DishFacet("taste", "风味", mapOf("sweet" to "香甜", "salty" to "咸鲜"))
    )

    @Test fun splitOnlyCategoryValuesAndPreserveOrderWithinEachScope() {
        val shown = groups.tagSections(menu, groups[0], "", sorting = false)
        assertEquals(listOf("本菜单", "其他菜单"), shown.map { it.title })
        assertEquals(listOf(listOf("egg", "bun"), listOf("fish", "steak")), shown.map { it.ids })
        assertEquals(listOf("sweet", "salty"), groups.tagSections(menu, groups[1], "", false).single().ids)
    }

    @Test fun filteringOmitsEmptySectionsAndGroupSearchFindsMatchingTags() {
        assertEquals("其他菜单", groups.tagSections(menu, groups[0], "水", false).single().title)
        assertEquals(listOf("taste"), groups.tagSections(menu, null, "香甜", false).single().ids)
        assertTrue(groups.tagSections(menu, groups[0], "不存在", false).isEmpty())
    }

    @Test fun sortingUsesUnfilteredGlobalOrderSoMoveArrowsTargetTheRowOnScreen() {
        val sorted = groups.tagSections(menu, groups[0], "主", true).single()
        assertEquals(groups[0].tags.keys.toList(), sorted.ids)
        assertEquals(listOf("menu.category", "taste"), groups.tagSections(menu, null, "风", true).single().ids)
    }
}
