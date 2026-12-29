package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class FamilyMealsTest {
    @get:Rule val temp = TemporaryFolder()
    @Test fun braisedRiceIsOnlyOnTheShelfAndNeverInjectedByUpgrade() {
        val menu = MealMenu("home", Meal.DINNER, "夜宵", categoriesFor(Meal.DINNER))
        val library = PackLibrary(listOf(temp.baseDefinitions()))
        val rice = menu.stock(library = library).single { it.foodId == "shiyun:food/braise" }
        assertEquals("braise", rice.id)
        assertNull(rice.model)
        assertEquals("红烧肉饭", rice.name)
        assertEquals(setOf("主食", "主菜"), rice.groups)
        assertTrue(rice.methods.single() in PickerAxis.METHOD.options(menu.categories))
        assertTrue(menu.dishes.isEmpty())
        assertEquals(20, FamilyMeals.screening.foods.size)
        val old = FamilyLobby.upgrade(breakfast(rice.name), FamilyMeals.catalog, null)
        assertNull(old.menus.single().dishes.single().model)
    }

    private fun breakfast(vararg dishes: String) =
        MenuBook(listOf(Pool(Meal.BREAKFAST, "我家早饭", dishes.toList())))

    @Test fun emptyBooksAndPreviewPagesNeverRestoreAnotherPoolsMeal() {
        val orphan = "0:1:tea_egg\n0\tAUTO\nBREAKFAST\t旧餐\t茶叶蛋"
        for (book in listOf(MenuBook.decode(null), breakfast("鲜肉包").copy(page = 1))) {
            val (pool, state) = FamilyMeals.resume(book, false, "0:2:", orphan)
            assertTrue(pool.dishes.isEmpty())
            assertTrue(state.items.isEmpty())
            assertFalse(state.plan().pending)
            assertEquals(0, state.size)
            assertFalse(state.open(true))
        }
    }

    @Test fun emptySavedPoolDoesNotRegainPortionsFromAStalePlan() {
        for (legacy in listOf(false, true)) {
            val state = FamilyMeals.resume(breakfast(), legacy, "0:2:", null).second
            assertTrue(state.items.isEmpty())
            assertEquals(0, state.size)
            assertFalse(state.open(false))
            assertFalse(state.open(true))
        }
    }

    @Test fun aPreviouslySavedFullBreakfastRemainsIntact() {
        val names = FamilyMeals.catalog.map { it.title }
        val old = MenuBook.decode("0\tAUTO\nBREAKFAST\t早市二十味\t" + names.joinToString("\t"))
        val (pool, state) = FamilyMeals.resume(old, false, null, null)
        assertEquals("早市二十味", pool.name)
        assertEquals(names, pool.dishes)
        assertEquals(FamilyMeals.catalog, state.items)
        assertEquals(listOf("主食", "点心", "饮品"), state.plan().groups)
        assertEquals(listOf(1, 1, 1), state.counts)
        assertTrue(state.open(false))
        assertEquals(3, state.wall.distinct().size)
    }

    @Test fun corruptPendingNeverPreventsSelectingADifferentMeal() {
        val book = breakfast("鲜肉包", "葱油饼", "茶叶蛋", "豆浆")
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
        for (n in 2..3) {
            val dishes = listOf("糯米烧卖", "葱油饼", "豆浆油条").take(n)
            val book = breakfast(*dishes.toTypedArray())
            val state = FamilyMeals.session(book, false)
            assertEquals(List(n) { 1 }, state.counts)
            assertTrue(state.open(false))
            assertEquals("scallion_pie", state.wall.first())
            assertEquals("shaomai", state.wall[1])
            assertEquals(n, state.wall.distinct().size)
        }
    }

    @Test fun upgradeKeepsAnExistingBreakfastUnclassifiedWithoutAddingAnything() {
        val original = MenuBook.decode("0\tSAVER\nBREAKFAST\t早点\t茶叶蛋")
        val legacy = FamilyMeals.session(original, legacy = true)
        assertEquals(listOf("未分类"), legacy.plan().groups)
        assertEquals(listOf("茶叶蛋"), legacy.items.map { it.title })
        assertEquals(1, legacy.size)
        assertTrue(legacy.open(false))
        assertFalse(legacy.canSwap(0))
        assertEquals(listOf("tea_egg"), legacy.wall)
        assertFalse(FamilyMeals.session(original.save(0, original.active.copy(dishes = emptyList())), true).open(true))
    }

    @Test fun aSingleModelAndAHandwrittenDishHaveNoExtraCategories() {
        val state = FamilyMeals.session(breakfast("茶叶蛋", "甜豆花"), false)
        assertEquals(listOf("点心", "未分类"), state.plan().groups)
        assertTrue(state.open(false))
        assertEquals(listOf("tea_egg", DishCard.key("甜豆花")), state.wall)
        assertFalse(state.canSwap(0))
        assertFalse(state.canSwap(1))
    }

    @Test fun userPoolIsTheOnlyDrawSourceAndPunctuationIsData() {
        val names = listOf("一、二:三,辣", "鲜肉包", "小笼🥟")
        val book = MenuBook(listOf(Pool(Meal.DINNER, "家常", names)))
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

    @Test fun breakfastSwapsOnlyWithinTheSelectedDishesOfThatCategory() {
        val menu = breakfast("茶叶蛋", "甜豆花", "葱油饼", "鲜肉包", "豆浆")
        val session = FamilyMeals.session(menu, false)
        assertEquals(menu.active.dishes, session.items.map { it.title })
        assertEquals(listOf("主食", "点心", "饮品", "未分类"), session.plan().groups)
        assertTrue(session.groups.all { it.dishes.isNotEmpty() })
        assertTrue(session.open(false))
        val first = session.wall
        assertTrue(session.canSwap(0))
        assertTrue(session.swap(0, false))
        assertEquals(setOf("buns", "scallion_pie"), setOf(first[0], session.wall[0]))
        val fixed = listOf("tea_egg", "soy_milk", DishCard.key("甜豆花"))
        assertEquals(fixed, first.drop(1))
        assertEquals(fixed, session.wall.drop(1))
        assertFalse(session.canSwap(1))
        assertFalse(session.swap(1, true))
    }

    @Test fun oldFamilyPageRestoresTheOriginalSinglePoolSnapshotByIndex() {
        val book = MenuBook.decode("3\tFINE\nBREAKFAST\t早\nLUNCH\t午\nDINNER\t晚\nBREAKFAST\t新名字\t其他菜")
        val pending = "1:2:buns,tea_egg\n0\tAUTO\nBREAKFAST\t夜餐\t茶叶蛋\t鲜肉包\t原味豆花"
        assertEquals("pending.3", FamilyMeals.slot(book.page))
        val (pool, state) = FamilyMeals.resume(book, true, null, pending)
        assertEquals("夜餐", pool.name)
        assertEquals(listOf("茶叶蛋", "鲜肉包", "原味豆花"), state.items.map { it.title })
        assertEquals(listOf("未分类"), state.plan().groups)
        assertEquals(listOf("buns", "tea_egg"), state.wall)
        assertTrue(state.swap(0, false))
        assertEquals(listOf(DishCard.key("原味豆花"), "tea_egg"), state.wall)
    }

    @Test fun oldPendingSurvivesPoolRenameAndChangingActivePage() {
        val before = breakfast("茶叶蛋").save(1, Pool(Meal.LUNCH, "家常", listOf("番茄", "蒸鱼")))
        val meal = FamilyMeals.session(before, false)
        assertTrue(meal.open(false))
        val orders = mapOf(FamilyMeals.slot(before.page) to FamilyMeals.pending(before.active, meal))
        fun resume(book: MenuBook) = FamilyMeals.resume(book, false, null, orders[FamilyMeals.slot(book.page)])
        val edited = before.save(1, Pool(Meal.DINNER, "夜食", listOf("新菜")))
        val away = edited.copy(page = 0)
        assertFalse(resume(away).second.plan().pending)
        val (snapshot, session) = resume(MenuBook.decode(away.encode()).copy(page = 1))
        assertEquals(before.active, snapshot)
        assertEquals(meal.wall, session.wall)
        assertEquals(edited.active, FamilyMeals.resume(edited,false,null,null).first)
        assertTrue(FamilyMeals.resume(edited, false, null, null).second.wall.isEmpty())
    }

    @Test fun noExtraServingOrRerollWhenPlanIsRestored() {
        val before = breakfast("鲜肉包", "葱油饼", "茶叶蛋", "豆浆")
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
