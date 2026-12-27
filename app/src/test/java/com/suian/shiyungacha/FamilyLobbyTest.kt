package com.suian.shiyungacha

import android.content.Context
import org.junit.Assert.*
import org.junit.Test

class FamilyLobbyTest {
    private class Dining : FamilyDining {
        override val catalog = List(20) { Food("dish$it", "早餐$it") }
        val changes = mutableListOf<Pair<MenuBook, MenuBook>>()
        val pending = mutableSetOf<Int>()
        val saved = mutableMapOf<Int, MealPlan>()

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

    @Test fun freshUserMustCreateAPoolBeforeDrawing() {
        val writes = mutableListOf<String>()
        val fresh = FamilyLobby.open(null, Dining()) { raw, _ -> writes.add(raw) }
        assertTrue("没有用户确认，不应提前建池或发一张示例菜单", fresh.book.pools.isEmpty())
        assertTrue(writes.isEmpty())
        assertEquals("新建奖池", fresh.action.label)
        assertNull(fresh.plan)
    }

    private fun ownMenu() = MenuBook(listOf(
        Pool(Meal.BREAKFAST, "早点", listOf("包子", "豆浆")),
        Pool(Meal.LUNCH, "午餐", listOf("面")),
        Pool(Meal.DINNER, "晚餐", listOf("鱼")),
    ))

    @Test fun catalogIsReadOnlyUntilTheUserSavesTheChosenDishes() {
        val dining = Dining()
        val writes = mutableListOf<String>()
        val fresh = FamilyLobby.open(null, dining) { raw, _ -> writes.add(raw) }
        assertEquals(20, fresh.catalog.size)
        assertTrue(fresh.refresh().book.pools.isEmpty())
        assertTrue(writes.isEmpty())
        val noon = fresh.save(fresh.book.copy(page = 1, quality = Quality.FINE))
        assertTrue(MenuBook.decode(writes.single()).pools.isEmpty())
        assertNull(noon.plan)
        assertSame(noon, noon.configure(0, listOf(1)))
        val selected = Pool(Meal.LUNCH, "带饭", listOf(noon.catalog[3].title, "炒青菜"))
        val added = noon.save(noon.book.save(0, selected), fromEditor = true)
        assertEquals("今天吃什么", added.action.label)
        val reopened = FamilyLobby.open(writes.last(), dining) { _, _ -> fail() }
        assertEquals(listOf(selected), reopened.book.pools)
        assertEquals(Quality.FINE, reopened.book.quality)
        val cleared = added.save(added.book.save(0, selected.copy(dishes = emptyList())), fromEditor = true)
        assertEquals("添加菜品", cleared.action.label)
        assertTrue(FamilyLobby.open(writes.last(), dining) { _, _ -> fail() }.book.active.dishes.isEmpty())
        assertEquals(20, cleared.catalog.size)
        assertTrue(FamilyLobby.open(null, null) { _, _ -> fail() }.catalog.isEmpty())
    }

    @Test fun aPendingMealFollowsItsOwnPoolAcrossNavigationAndResume() {
        val dining = Dining()
        val writes = mutableListOf<String>()
        val book = ownMenu()
        val home = FamilyLobby.open(book.encode(), dining) { raw, _ -> writes.add(raw) }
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
        val book = ownMenu()
        val home = FamilyLobby.open(book.encode(), dining) { _, _ -> }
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
        val book = ownMenu()
        val home = FamilyLobby.open(book.encode(), dining) { _, _ -> }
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

    @Test fun oldFactoryListsMustBeReviewedBeforeDrawingButPersonalMenusStillOpen() {
        val raw = "0\tFINE\nBREAKFAST\t早餐\t茶叶蛋\nLUNCH\t午餐\t番茄鸡蛋面\t红烧牛肉饭\t三鲜饺子\nDINNER\t我家\t青椒肉丝"
        val first = FamilyLobby.open(raw, Dining()) { _, _ -> fail("只打开旧餐单不改动原文") }
        assertEquals("确认奖池", first.action.label)
        assertEquals(raw, first.book.encode())
        val mine = FamilyLobby.open(raw.replaceFirst("0", "2"), Dining()) { _, _ -> fail() }
        assertEquals("今天吃什么", mine.action.label)
    }

    @Test fun oldBreakfastCanBeConfirmedUnchangedWithoutConfirmingOtherPools() {
        val dining = Dining()
        val raw = "0\tAUTO\nBREAKFAST\t早餐\t" + dining.catalog.joinToString("\t") { it.title } +
            "\nLUNCH\t午餐\t番茄鸡蛋面\t红烧牛肉饭\t三鲜饺子\nDINNER\t晚餐\t清蒸鲈鱼\t宫保鸡丁\t砂锅豆腐"
        var approvals: Set<Int>? = null
        val old = FamilyLobby.open(raw, dining) { _, todo -> approvals = todo }
        assertEquals("确认奖池", old.action.label)
        assertSame(old, old.configure(0, listOf(1, 0)))
        assertSame(old, old.save(old.book))
        assertNull(approvals)
        val lunch = old.save(old.book.copy(page = 1))
        assertEquals(setOf(0, 1, 2), approvals)
        assertEquals("确认奖池", lunch.action.label)
        dining.pending.add(0)
        val busy = lunch.save(old.book)
        assertEquals("继续选餐", busy.action.label)
        dining.pending.clear()
        val back = busy.refresh()
        assertEquals("确认奖池", back.action.label)
        val ok = back.save(back.book, fromEditor = true)
        assertEquals(raw, ok.book.encode())
        assertEquals(setOf(1, 2), approvals)
        assertEquals("今天吃什么", FamilyLobby.open(raw, dining, approvals) { _, _ -> fail() }.action.label)
        assertEquals("确认奖池", ok.save(lunch.book).action.label)
        val explicit = MenuBook().save(0, ok.book.active)
        assertEquals("今天吃什么", FamilyLobby.open(explicit.encode(), dining) { _, _ -> fail() }.action.label)
    }
}
