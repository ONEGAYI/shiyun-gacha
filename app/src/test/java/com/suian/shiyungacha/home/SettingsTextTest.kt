package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class SettingsTextTest {
    private val breakfast = MealMenu("m", Meal.BREAKFAST, "日常", categoriesFor(Meal.BREAKFAST))
    private val category = breakfast.tagFacets().first { it.id == PickerAxis.GROUP.id }

    @Test fun groupSettingsExplainTheirDependencyAndUseActualLabels() {
        assertTrue(category.drawingHint().contains("主食"))
        assertTrue(category.drawingHint().contains("饮品"))
        val renamed = category.copy(tags = mapOf("主食" to "面点", "饮品" to "热饮"))
        assertTrue(renamed.drawingHint().contains("面点"))
        assertFalse(renamed.drawingHint().contains("主食"))
        assertTrue(category.copy(tags = emptyMap()).drawingHint().contains("添加标签"))
        assertTrue(renamed.copy(enabled = false, draw = false).drawingHint().contains("同时"))
        assertTrue(DishFacet("local", "店铺", tags = mapOf("shop" to "食堂")).drawingHint().contains("同一家店"))
        assertFalse(DishFacet("shop", "口味", tags = mapOf("a" to "香辣")).drawingHint().contains("清淡"))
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
