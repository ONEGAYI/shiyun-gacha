package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MarketEntryTest {
    @Test fun refreshingTheLibraryKeepsAnExplicitPortionMoveWhileSupplying() {
        val menu = MealMenu("m", Meal.LUNCH, "午饭", categoriesFor(Meal.LUNCH))
        val amount = PortionEdit(false, mapOf("主食" to 2), budgetFen = 1200L)
        val adding = MealPath(FamilyLobby().save(menu)).measure().tune(amount).supply()
        val moved = adding.change(requireNotNull(adding.basket!!.removeCategory(
            "主食", mapOf(CURRENT_PLAN to "主菜"))))
        val after = moved.withBook(moved.lobby.registerDefinitions(PackLibrary())).save()
        assertEquals(amount.copy(counts = mapOf("主菜" to 2)), after.panel!!.amount)
    }

    @Test fun refreshingWhileAddingToAnExistingTableCannotLoadAnUnrelatedInterruptedCount() {
        val menu = MealMenu("m", Meal.LUNCH, "午饭", categoriesFor(Meal.LUNCH))
        val interrupted = PortionEdit(true, emptyMap(), budgetFen = 500L)
        val table = Combination(counts = mapOf("主食" to 2), budgetFen = 1200L)
        val route = MealPath(FamilyLobby().save(menu).tune(menu.id, interrupted)).measure(table).supply()
        val refreshed = route.withBook(route.lobby.registerDefinitions(PackLibrary()))
        assertEquals(table, refreshed.back().panel!!.amount.combination)
        assertEquals(interrupted, refreshed.lobby.tuning[menu.id])
    }

    @Test fun missingIdsUseStableLooksVariantsAndSeparatePresetsNeverNamesOrDownloadHints() {
        val hint = MenuPackHint("@other/cafe", "店铺", "1.0.0", "https://example.org")
        val iced = DishVariant("ice", setOf("cold"), appearance = VariantAppearance("cafe:food/iced"))
        val latte = MenuDish("a", "楼下拿铁", foodId = "shiyun:food/coffee", reference = MenuReference(hint),
            variants = listOf(iced), adoption = DishAdoption("cafe:food/latte"))
        val menu = MealMenu("menu", Meal.BREAKFAST, "上班", emptyList(), dishes = listOf(
            latte, MenuDish("b", "公司咖啡", foodId = latte.foodId),
            MenuDish("c", "汉堡", photo = "own.jpg"), MenuDish("d", "茶叶蛋", model = "tea_egg"),
        ), facets = listOf(DishFacet("temperature", "冷热", mapOf("cold" to "冰"))))

        assertEquals(setOf("shiyun:food/coffee", "cafe:food/iced", "cafe:food/latte", "shiyun:food/egg"),
            menu.availability(PackLibrary()).missingIds)
    }
}
