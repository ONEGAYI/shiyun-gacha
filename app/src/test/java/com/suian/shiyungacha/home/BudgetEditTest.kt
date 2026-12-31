package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class BudgetEditTest {
    private val menu = MealMenu("m", Meal.BREAKFAST, "公司楼下", categoriesFor(Meal.BREAKFAST))

    @Test fun aSinglePortionCanHaveALimitAndOnlyBlankMeansUnlimited() {
        val any = PortionEdit.from(Combination())
        val limited = any.withBudget("15.03")!!
        assertEquals(Combination(budgetFen = 1503L), limited.combination)
        assertTrue(limited.canNamePreset)
        assertEquals(0L, limited.withBudget("0")!!.combination.budgetFen)
        assertEquals(any, limited.withBudget(""))
        for (text in listOf("-2", "1.234", "十五", "92233720368547758.08")) {
            assertNull(text, limited.withBudget(text))
        }
    }

    @Test fun aTemporaryLimitDoesNotOverwriteTheSavedOneEvenAfterReopening() {
        val open = MealPath(FamilyLobby().save(menu)).measure()
        val limited = open.panel!!.amount.withBudget("15")!!
        val saved = open.tune(limited.copy(name = "上班")).keepPreset().closePanel()
        val editor = MealPath(MenuCodec.decode(MenuCodec.encode(saved.lobby))).edit().measure()
        val preset = editor.panel!!.amount
        assertEquals(Combination(name = "上班", budgetFen = 1500L), preset.combination)
        assertEquals(preset, preset.withBudget("15.00"))
        val once = preset.withBudget("10")!!
        assertNull(once.preset)
        val applied = editor.tune(once).toEditor()
        assertEquals(Combination(budgetFen = 1000L), applied.basket!!.plan)
        assertEquals(1500L, applied.menu!!.defaultCombination.budgetFen)
        val updated = applied.measure().tune(once.copy(name = "上班")).keepPreset().toEditor().save()
        assertEquals(1000L, updated.menu!!.presets.single().budgetFen)
    }

    @Test fun editingTheLimitResetsRepeatPermissionButAdjustingTheMealKeepsItsLimit() {
        val start = PortionEdit.from(Combination("赶车", mapOf("主食" to 1), budgetFen = 1200L), allow = true)
        val once = start.withBudget("9.50")!!
        assertFalse(once.allowRepeat)
        val plan = once.withWhole(TagRule(none = setOf("饮品")), null)
            .withCategoryCount("主食", 2).reduceTo(mapOf("主食" to 1))
        val adding = MealPath(FamilyLobby().save(menu)).measure().tune(plan).supply()
        assertEquals(950L, adding.basket!!.plan.budgetFen)
        assertEquals(950L, adding.save().panel!!.amount.combination.budgetFen)
    }
}
