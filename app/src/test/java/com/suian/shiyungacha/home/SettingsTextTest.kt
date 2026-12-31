package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class SettingsTextTest {
    private val breakfast = MealMenu("m", Meal.BREAKFAST, "日常", categoriesFor(Meal.BREAKFAST))
    private val category = breakfast.tagFacets().first { it.id == PickerAxis.GROUP.id }

    @Test fun examplesContrastFindingAndDrawingWithTheSameLocalTag() {
        val method = breakfast.tagFacets().first { it.id == PickerAxis.METHOD.id }
        assertEquals(TagUse.FIND, method.tagUse)
        assertTrue(TagUse.FIND.hint(method).contains("蒸制"))
        assertTrue(TagUse.FIND.hint(method).contains("筛选"))
        assertTrue(TagUse.DRAW.hint(method).contains("蒸制"))
        assertTrue(TagUse.DRAW.hint(method).contains("这餐怎么搭"))
        assertTrue(TagUse.OFF.hint(method).contains("保留"))
        val custom = DishFacet("mine", "做法", mapOf("a" to "冷萃"), enabled = false)
        for (option in listOf(TagUse.FIND, TagUse.DRAW)) {
            assertTrue(option.hint(custom).contains("冷萃"))
            assertFalse(option.hint(custom).contains("蒸制"))
            assertTrue(option.hint(custom.copy(tags = emptyMap())).contains("添加标签"))
            assertFalse(option.hint(category.copy(tags = mapOf(UNGROUPED to UNGROUPED))).contains(UNGROUPED))
        }
    }

    @Test fun drawingExamplesFollowTheMenuEvenBeforeEnablingTheGroup() {
        val renamed = category.copy(tags = mapOf("主食" to "面点", "饮品" to "热饮"), enabled = false, draw = false)
        assertTrue(TagUse.DRAW.hint(category).contains("主食"))
        assertTrue(TagUse.DRAW.hint(category).contains("饮品"))
        assertTrue(TagUse.DRAW.hint(renamed).contains("面点"))
        assertFalse(TagUse.DRAW.hint(renamed).contains("主食"))
        assertTrue(TagUse.DRAW.hint(DishFacet("local", "店铺", mapOf("shop" to "食堂"))).contains("同一家店"))
        assertFalse(TagUse.DRAW.hint(DishFacet("shop", "口味", mapOf("a" to "香辣"))).contains("清淡"))
    }

    @Test fun everyChoiceHasItsOwnEffectAndNeverClaimsAnExactProbability() {
        val repeat = RepeatRule.entries.map { it.explanation() }
        assertEquals(4, repeat.distinct().size)
        assertTrue(RepeatRule.ASK.explanation().contains("先问"))
        assertTrue(RepeatRule.NEVER.explanation().contains("不同"))
        assertEquals(4, Quality.entries.map { it.explanation() }.distinct().size)
        assertTrue(Quality.AUTO.explanation().contains("发热"))
    }
}
