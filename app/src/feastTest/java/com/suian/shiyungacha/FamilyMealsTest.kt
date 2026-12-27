package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class FamilyMealsTest {
    @Test fun corruptPendingNeverPreventsSelectingADifferentMeal() {
        val book = FamilyMeals.initialBook()
        val state = FamilyMeals.session(book, false)
        state.select(2)
        val desired = state.pack()
        assertTrue(state.open(false))
        val good = FamilyMeals.pending(book.active, state)
        for (bad in listOf(good.substringBefore('\n') + "\n", "garbage",
            good.replace("\n0\t", "\n8\t"), "0:1,0,0:not_a_dish\n" + book.encode())) {
            val (pool, restored) = FamilyMeals.resume(book, false, desired, bad)
            assertEquals(book.active, pool)
            assertFalse(restored.plan().pending)
            assertEquals(2, restored.selected)
        }
    }

    @Test fun dailyAssignsSharedDishesToScarceCategoriesBeforeDroppingAPortion() {
        val raw = FamilyMeals.initialBook()
        for (n in 2..3) {
            val dishes = listOf("糯米烧卖", "葱油饼", "豆浆油条").take(n)
            val book = raw.save(0, raw.active.copy(dishes = dishes))
            val state = FamilyMeals.session(book, false)
            assertEquals(List(n) { 1 }, state.counts)
            assertTrue(state.open(false))
            assertEquals("scallion_pie", state.wall.first())
            assertEquals("shaomai", state.wall[1])
            assertEquals(n, state.wall.distinct().size)
        }
    }

    @Test fun newBreakfastContainsTheTwentyModelsButUpgradeNeverAddsAnything() {
        val fresh = FamilyMeals.initialBook()
        val breakfast = FamilyMeals.session(fresh, legacy = false)
        assertEquals(20, fresh.active.dishes.distinct().size)
        assertEquals(FeastSession().items, breakfast.items)
        assertEquals(listOf(1, 1, 1), breakfast.counts)
        assertEquals(listOf("主食", "点心", "饮品"), breakfast.plan().groups)
        assertTrue(breakfast.open(false))
        assertEquals(3, breakfast.wall.distinct().size)

        val original = MenuBook(quality = Quality.SAVER)
        val legacy = FamilyMeals.session(MenuBook.decode(original.encode()), legacy = true)
        assertEquals(listOf("未分类"), legacy.plan().groups)
        assertEquals(listOf("茶叶蛋"), legacy.items.map { it.title })
        assertEquals(1, legacy.size)
        assertTrue(legacy.open(false))
        assertFalse(legacy.canSwap(0))
        assertEquals(listOf("tea_egg"), legacy.wall)
        assertFalse(FamilyMeals.session(original.save(0, original.active.copy(dishes = emptyList())), true).open(true))
    }

    @Test fun userPoolIsTheOnlyDrawSourceAndPunctuationIsData() {
        val names = listOf("一、二:三,辣", "鲜肉包", "小笼🥟")
        val book = MenuBook().save(3, Pool(Meal.DINNER, "家常", names))
        val state = FamilyMeals.session(book, false)
        assertEquals(names, state.items.map { it.title })
        assertTrue(state.items.any { it.key == "buns" })
        state.adjust(0, 1)
        assertTrue(state.open(false))
        val fixed = state.wall[1]
        assertTrue(state.swap(0, false))
        assertEquals(fixed, state.wall[1])
        val restored = FamilyMeals.session(book, false)
        restored.restore(state.pack())
        assertEquals(state.wall, restored.wall)
        assertEquals(2, restored.counts.single())
        assertTrue(restored.plan().pending)
        assertTrue(restored.open(false))
        assertTrue(restored.accept().all { restored.byId.getValue(it).title in names })
        assertFalse(restored.plan().pending)
    }

    @Test fun editedBreakfastHasNoGhostSlotsAndNewDishesAreReachable() {
        val book = FamilyMeals.initialBook()
        val menu = book.save(0, book.active.copy(dishes = listOf("茶叶蛋", "甜豆花")))
        val session = FamilyMeals.session(menu, false)
        assertEquals(setOf("茶叶蛋", "甜豆花"), session.items.map {it.title}.toSet())
        assertTrue(session.groups.all { it.dishes.isNotEmpty() })
        session.configure(0, List(session.groups.size) { 1 })
        assertTrue(session.open(false))
        assertTrue(session.wall.contains(DishCard.key("甜豆花")))
        assertFalse(session.canSwap(0))
    }

    @Test fun oldPendingSurvivesPoolRenameAndChangingActivePage() {
        val before = MenuBook().save(3,Pool(Meal.LUNCH,"家常",listOf("番茄","蒸鱼")))
        val meal = FamilyMeals.session(before, false)
        assertTrue(meal.open(false))
        val packed = FamilyMeals.pending(before.active, meal)
        val edited = before.save(3, Pool(Meal.DINNER,"夜食", listOf("新菜")))
        val (snapshot, session) = FamilyMeals.resume(edited,false,null,packed)
        assertEquals(before.active, snapshot)
        assertEquals(meal.wall, session.wall)
        assertEquals(edited.active, FamilyMeals.resume(edited,false,null,null).first)
        assertNotEquals(FamilyMeals.slot(0), FamilyMeals.slot(3))
        assertTrue(FamilyMeals.resume(edited, false, null, null).second.wall.isEmpty())
    }

    @Test fun noExtraServingOrRerollWhenPlanIsRestored() {
        val before = FamilyMeals.initialBook()
        val trial = FamilyMeals.session(before, false)
        trial.configure(2, listOf(2, 0, 1))
        val plan = trial.pack()
        val state = FamilyMeals.resume(before, false, plan, null).second
        assertEquals(2, state.selected)
        assertEquals(listOf(2, 0, 1),state.counts)
        assertEquals(3, state.size)
        assertFalse(state.plan().pending)
        assertTrue(state.open(false))
        val pending = FamilyMeals.pending(before.active,state)
        val resumed = FamilyMeals.resume(before, false, plan, pending).second
        assertEquals(state.wall, resumed.wall)
        assertEquals(state.wall,resumed.accept())
        assertTrue(resumed.accept().isEmpty())
    }
}
