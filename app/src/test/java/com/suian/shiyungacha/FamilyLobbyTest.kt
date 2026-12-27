package com.suian.shiyungacha

import android.content.Context
import org.junit.Assert.*
import org.junit.Test

class FamilyLobbyTest {
    private class Dining : FamilyDining {
        var starts = 0
        val changes = mutableListOf<Pair<MenuBook, MenuBook>>()
        val pending = mutableSetOf<Int>()
        val saved = mutableMapOf<Int, MealPlan>()
        override fun initialBook(): MenuBook {
            starts++
            return MenuBook().save(0, Pool(Meal.BREAKFAST, "早餐", List(20) { "早餐$it" }))
        }

        override fun plan(book: MenuBook) = (saved[book.page] ?: MealPlan(
            groups = listOf("主食", "饮品"),
            presets = listOf("赶车", "日常"),
            portions = listOf(listOf(1, 0), listOf(1, 1)),
            selected = 1, counts = listOf(1, 1), pending = false,
        )).copy(pending = book.page in pending)

        override fun changed(before: MenuBook, after: MenuBook) {
            changes.add(before to after)
        }
        override fun savePlan(book: MenuBook, selected: Int, counts: List<Int>) {
            saved[book.page] = plan(book).copy(selected = selected, counts = counts)
        }
        override fun enter(context: Context, book: MenuBook, journal: Boolean) = Unit
    }

    @Test fun onlyNewFamilyBooksGetTheFullBreakfast() {
        val dining = Dining()
        var stored: String? = null
        val fresh = FamilyLobby.open(null, dining) { stored = it }
        assertEquals(20, fresh.book.active.dishes.size)
        assertEquals(fresh.book, FamilyLobby.open(stored, dining) { fail() }.book)

        val old = "1\tFINE\nBREAKFAST\t早点\t粥\nLUNCH\t午餐\nDINNER\t晚餐\t汤"
        val existing = FamilyLobby.open(old, dining) { fail() }
        assertEquals(old, existing.book.encode())
        assertEquals(1, dining.starts)

        val legacy = FamilyLobby.open(null, null) { fail() }
        assertEquals(MenuBook(), legacy.book)
        assertNull(legacy.plan)
    }

    @Test fun aPendingMealFollowsItsOwnPoolAcrossNavigationAndResume() {
        val dining = Dining()
        val writes = mutableListOf<String>()
        val book = MenuBook()
        val home = FamilyLobby.open(book.encode(), dining) { writes.add(it) }
        assertEquals("今天吃什么", home.action.label)
        dining.pending.add(0)
        val back = home.refresh()
        assertEquals("继续选餐", back.action.label)
        val lunch = book.copy(page = 1)
        val other = back.save(lunch)
        assertEquals("今天吃什么", other.action.label)
        val empty = lunch.save(1, lunch.active.copy(dishes = emptyList()))
        val edited = other.save(empty)
        assertEquals("添加菜品", edited.action.label)
        assertSame(edited, edited.save(empty))
        val breakfast = empty.copy(page = 0, quality = Quality.FINE)
        val again = edited.save(breakfast)
        assertEquals("继续选餐", again.action.label)
        dining.pending.clear()
        assertEquals("今天吃什么", again.refresh().action.label)
        assertEquals(listOf(book to lunch, lunch to empty, empty to breakfast), dining.changes)
        assertEquals(listOf(lunch, empty, breakfast), writes.map { MenuBook.decode(it) })
    }

    @Test fun planEditsAreLocalAndPresetsRemainReusableAfterCustomDraws() {
        val dining = Dining()
        val book = MenuBook()
        val home = FamilyLobby.open(book.encode(), dining) { }
        val plan = home.plan!!
        val single = home.configure(0, plan.portions[0])
        val rush = single.plan!!
        assertEquals("赶车", rush.choice)
        assertEquals("单抽", rush.drawCount)
        val custom = single.configure(0, listOf(10, 2))
        val breakfast = custom.plan!!
        assertEquals("自选", breakfast.choice)
        assertEquals("12连抽", breakfast.drawCount)
        assertEquals(listOf(1, 0), breakfast.portions[0])
        val lunch = custom.save(book.copy(page = 1))
        val standard = lunch.plan!!
        assertEquals("日常", standard.choice)
        assertEquals("2连抽", standard.drawCount)
        assertEquals(breakfast, lunch.save(book).plan)
        assertEquals(setOf(0), dining.saved.keys)
    }

    @Test fun pendingLocksBothMenuAndPlanWithoutBlockingOtherPools() {
        val dining = Dining()
        val book = MenuBook()
        val home = FamilyLobby.open(book.encode(), dining) { }
        assertSame(home, home.configure(0, listOf(0, 0)))
        dining.pending.add(0)
        val busy = home.refresh()
        assertSame(busy, busy.configure(0, listOf(1, 0)))
        assertTrue(dining.saved.isEmpty())
        assertSame(busy, busy.save(book.save(0, book.active.copy(dishes = emptyList()))))
        assertTrue(dining.changes.isEmpty())
        val other = busy.save(book.save(3, Pool(Meal.BREAKFAST, "夜宵", listOf("粥"))))
        assertEquals("今天吃什么", other.action.label)
        assertEquals(3, other.book.page)
    }

    @Test fun addingAnExampleIsOptInAndKeepsTheOriginalPendingBreakfastIntact() {
        val dining = Dining()
        dining.pending.add(0)
        val old = MenuBook(quality = Quality.FINE)
        var stored = old.encode()
        val home = FamilyLobby.open(stored, dining) { stored = it }
        val offered = home.withBreakfastExample()!!
        assertEquals(old.encode(), stored)
        assertTrue(dining.changes.isEmpty())
        val added = home.save(offered)
        assertEquals(old.pools, added.book.pools.dropLast(1))
        assertEquals(3, added.book.page)
        assertEquals(Quality.FINE, added.book.quality)
        assertEquals(Pool(Meal.BREAKFAST, "早市二十味", List(20) { "早餐$it" }), added.book.active)
        assertEquals(listOf(old to added.book), dining.changes)
        assertEquals("今天吃什么", added.action.label)
        val reopened = FamilyLobby.open(stored, dining) { stored = it }
        assertEquals(added.book, reopened.book)
        assertNull(reopened.withBreakfastExample())
        assertEquals("继续选餐", reopened.save(added.book.copy(page = 0)).action.label)
    }

    @Test fun examplesRequireFamilyDiningAndConsiderBothTheSceneAndAllDishes() {
        val dining = Dining()
        assertNull(FamilyLobby.open(null, null) { fail() }.withBreakfastExample())
        val full = dining.initialBook()
        val renamed = full.active.copy(name = "我家早餐", dishes = full.active.dishes.reversed() + "酸奶")
        assertNull(FamilyLobby.open(full.save(0, renamed).encode(), dining) { fail() }.withBreakfastExample())

        val old = MenuBook()
            .save(3, renamed.copy(meal = Meal.DINNER, name = "早市二十味"))
            .save(4, renamed.copy(dishes = renamed.dishes.drop(1), name = "早市二十味2"))
        val example = FamilyLobby.open(old.encode(), dining) { fail() }.withBreakfastExample()!!
        assertEquals("早市二十味3", example.active.name)
        assertEquals(old.pools, example.pools.dropLast(1))
        assertEquals(full.active.dishes, example.active.dishes)
    }
}
