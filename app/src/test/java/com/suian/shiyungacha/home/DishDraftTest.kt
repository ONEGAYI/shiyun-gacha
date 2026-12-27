package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class DishDraftTest {
    private val lunch = Pool(Meal.LUNCH, "工作日", listOf("小炒肉", "水蒸蛋"))
    private val book = MenuBook(listOf(lunch))

    @Test fun newPoolTakesOnlyTheCurrentSceneAndOffersItsName() {
        val draft = book.draft(book.pools.size)
        assertEquals(Pool(Meal.LUNCH, "午餐", emptyList()), draft)
        assertEquals(listOf(lunch), book.pools)
    }

    @Test fun firstLunchFromPreviewSavesOnlyTheConfirmedSubset() {
        val preview = MenuBook(page = 1)
        val index = preview.pools.size
        val draft = preview.draft(index)
        assertEquals(listOf("茶叶蛋"), DishPicks(draft).toggle("茶叶蛋").names)
        val chosen = DishPicks(draft).toggle("糯米烧卖").toggle("豆浆").confirm()
        val reopened = MenuBook.decode(preview.save(index, chosen).encode())
        assertEquals(listOf(Pool(Meal.LUNCH, "午餐", listOf("糯米烧卖", "豆浆"))), reopened.pools)
        assertTrue(preview.pools.isEmpty())
    }

    @Test fun pickerStagesOnlyNewChoicesUntilConfirmedAndReopensUnchecked() {
        val pool = book.draft(0)
        val picks = DishPicks(pool).toggle("水蒸蛋").toggle("茶叶蛋").toggle("豆浆")
            .toggle("茶叶蛋").toggle("鲜肉包")
        assertEquals(listOf("豆浆", "鲜肉包"), picks.names)
        // 直接返回时丢掉本次勾选；重开后不沿用上次勾选。
        assertEquals(listOf("小炒肉", "水蒸蛋"), pool.dishes)
        assertTrue(DishPicks(pool).names.isEmpty())

        val added = picks.confirm()
        assertEquals(listOf("小炒肉", "水蒸蛋", "豆浆", "鲜肉包"), added.dishes)
        assertTrue(DishPicks(added).toggle("鲜肉包").names.isEmpty())
        assertEquals(listOf("小炒肉", "水蒸蛋"), book.active.dishes)
    }

    @Test fun onlyTheSuggestedNameFollowsSceneAndItMustAlsoBeUnique() {
        val existing = MenuBook(listOf(lunch, Pool(Meal.DINNER, "晚餐", emptyList())))
        val index = existing.pools.size
        val draft = existing.draft(index).changeScene(Meal.DINNER, suggested = true)
        assertEquals(Pool(Meal.DINNER, "晚餐", emptyList()), draft)
        assertTrue(existing.nameTaken(index, draft.name))
        assertFalse(existing.nameTaken(1, "晚餐"))
        val named = draft.copy(name = "周末").changeScene(Meal.LUNCH, suggested = false)
        assertEquals("周末", named.name)
        assertFalse(existing.nameTaken(index, named.name))
        assertEquals("晚餐", existing.draft(1).changeScene(Meal.LUNCH, suggested = false).name)
    }

    @Test fun handwrittenAndCatalogDishesShareOneEditableListAndMayAllBeRemoved() {
        val written = book.draft(1).editDish(0, "小米粥")
        val mixed = DishPicks(written).toggle("水蒸蛋").confirm()
        assertTrue(mixed.dishTaken(0, "水蒸蛋"))
        assertTrue(mixed.dishTaken(2, "小米粥"))
        assertFalse(mixed.dishTaken(1, "水蒸蛋"))
        val renamed = mixed.editDish(1, "虾仁蒸蛋")
        assertEquals(listOf("小米粥", "虾仁蒸蛋"), renamed.dishes)
        assertEquals(listOf("小米粥", "水蒸蛋"), mixed.dishes)
        val cleared = renamed.editDish(0, null).editDish(0, null)
        assertEquals(Pool(Meal.LUNCH, "午餐", emptyList()), book.save(1, cleared).active)
    }
}
