package com.suian.shiyungacha

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class FamilyLobbyTest {
    private val dishes = List(20) { Food("m$it", "菜$it") }
    private val rolls = MenuDish("m0", "菜0", "m0", setOf("主食", "点心"))
    private val milk = MenuDish("m1", "菜1", "m1", setOf("饮品"))
    private val daily = Combination("周末", linkedMapOf("主食" to 2, "饮品" to 1))
    private val house = MealMenu("home", Meal.BREAKFAST, "楼下", categoriesFor(Meal.BREAKFAST),
        listOf(rolls, milk), listOf(daily))
    private val noon = MealMenu("n", Meal.LUNCH, "食堂", categoriesFor(Meal.LUNCH),
        listOf(MenuDish("h0", "牛肉粉", groups = setOf("主食"))))
    private fun reload(state: FamilyLobby) = MenuCodec.decode(MenuCodec.encode(state))
    private val home = FamilyLobby().save(house)

    @Test fun firstUseHasThreeScenesButNotOneDishOrImplicitServing() {
        for (meal in Meal.entries) {
            val state = FamilyLobby(meal = meal)
            assertEquals(3, state.scenes.size)
            assertEquals(Meal.entries.toList(), state.scenes)
            assertNull(state.active)
            assertEquals("挑几道" + meal.title, state.action)
            val basket = state.begin()
            assertEquals(meal, basket.menu.meal)
            assertTrue(basket.menu.dishes.isEmpty())
            assertTrue(reload(state).menus.isEmpty())
        }
        assertEquals(Meal.BREAKFAST, currentMeal(9))
        assertEquals(Meal.LUNCH, currentMeal(14))
        assertEquals(Meal.DINNER, currentMeal(19))
    }

    @Test fun openingOnlyReadsSavedDishesAndNeverRequiresASecondConfirmation() {
        assertEquals("今天吃什么", home.action)
        assertEquals(Combination(), home.active!!.defaultCombination)
        assertEquals(1, home.active!!.defaultCombination.portions)
        assertEquals(house, reload(home).active)
        val empty = home.save(house.copy(dishes = emptyList()))
        assertEquals("挑几道早餐", empty.action)
        assertTrue(reload(empty).active!!.dishes.isEmpty())
    }

    @Test fun aDraftAndAnExistingTableCannotLockSavedMenusOrRewriteThem() {
        val draft = EditBasket(house.copy(name = "周五", dishes = listOf(rolls)), daily,
            writing = "新 口味🍵", fields = mapOf("flavor" to "鲜甜"))
        val mid = reload(home.edit(draft))
        assertEquals("今天吃什么", mid.action)
        assertEquals(draft, mid.begin())
        assertEquals(house, mid.active)
        assertEquals(house, mid.cancel(house.id).active)
        assertTrue(mid.cancel(house.id).drafts.isEmpty())
        assertEquals(draft.menu, mid.save(draft.menu).active)
        assertTrue(mid.save(draft.menu).drafts.isEmpty())
    }

    @Test fun switchingBetweenTwoBreakfastMenusDoesNotCreateAFourthSceneOrLoseDrafts() {
        val bus = house.copy(id = "bus", name = "赶车", dishes = listOf(milk))
        val book = home.edit(EditBasket(house.copy(name = "在改"), daily)).save(bus).save(noon)
        val opened = reload(book.copy(meal = Meal.BREAKFAST))
        assertEquals(3, opened.scenes.size)
        assertEquals(bus, opened.active)
        assertEquals("在改", opened.choose(house.id).begin().menu.name)
        assertEquals(noon, opened.copy(meal = Meal.LUNCH).active)
        assertEquals(house, opened.delete(bus.id).active)
        assertEquals(listOf(house, noon), reload(opened.delete(bus.id)).menus)
        assertNull(opened.copy(meal = Meal.DINNER).active)
    }

    @Test fun noAccidentalMenuCreationOnBackAndClear() {
        val start = FamilyLobby(meal = Meal.DINNER)
        val draft = start.begin()
        val edited = draft.copy(menu = draft.menu.copy(dishes = listOf(milk)))
        val mid = reload(start.edit(edited))
        assertNull(mid.active)
        assertEquals(edited, mid.begin())
        assertTrue(mid.cancel(edited.menu.id).drafts.isEmpty())
        assertTrue(mid.cancel(edited.menu.id).menus.isEmpty())
        assertEquals(1, mid.save(edited.menu).menus.size)
        val another = home.begin(newMenu = true)
        assertNotEquals(house.id, another.menu.id)
        assertEquals(house, home.edit(another).active)
        assertEquals(another, reload(home.edit(another)).latestDraft)
    }

    @Test fun presetAndTemporaryAdjustmentDoNotOverwriteEachOther() {
        val named = home.pickPreset("周末")
        val tweak = PortionEdit(false, mapOf("主食" to 12, "点心" to 1), true, "夜班")
        val recovered = reload(named.tune(house.id, tweak))
        assertEquals(tweak, recovered.tuning[house.id])
        assertEquals(daily, recovered.active!!.defaultCombination)
        assertEquals(13, tweak.combination.portions)
        assertEquals(3, recovered.active!!.defaultCombination.portions)
        assertEquals(named, recovered.tune(house.id, null))
        assertEquals(1, named.pickPreset(null).active!!.defaultCombination.portions)
        val temporary = recovered.edit(EditBasket(house, Combination()))
        assertNotNull(temporary.drafts[house.id])
        assertEquals(tweak, temporary.tuning[house.id])
    }

    @Test fun settingsAndLabelsWithPunctuationRoundTripOffline() {
        val custom = MenuDish("sp", "🥛、乳酪 · A:B", groups = setOf("点心", "主食"),
            flavors = setOf("咸", "奶香"), methods = setOf("烤"), ingredients = setOf("蛋"),
            photo = "face-photo.jpg")
        val sample = home.save(house.copy(dishes = house.dishes + custom))
        for (mode in RepeatRule.entries) {
            val book = sample.copy(rules = TableRules(mode, true, 8, 32, false, true), quality = Quality.SAVER)
            assertEquals(book, reload(book))
            assertEquals(book.active, MenuCodec.menu(MenuCodec.menu(book.active!!)))
        }
        assertEquals(RepeatRule.ASK, home.rules.repeat)
        assertFalse(home.rules.recent)
        assertEquals(3, home.rules.days)
        assertEquals(50, home.rules.reduction)
        assertEquals(TableRules(), MenuCodec.rules(JSONObject()))
    }

    @Test fun oldFactoryRowsAreKeptApartWithoutAnyReviewGate() {
        val raw = "0\tFINE\nBREAKFAST\t早餐\t茶叶蛋\nLUNCH\t午餐\t番茄鸡蛋面\t红烧牛肉饭\t三鲜饺子\nDINNER\t我家\t青椒肉丝"
        val book = FamilyLobby.upgrade(MenuBook.decode(raw), dishes, null)
        assertEquals(Quality.FINE, book.quality)
        assertEquals(3, book.menus.size)
        assertEquals(setOf("legacy-0", "legacy-1"), book.archive)
        assertEquals("挑几道早餐", book.action)
        assertTrue(book.begin().menu.dishes.isEmpty())
        assertEquals(listOf("茶叶蛋"), book.menus[0].dishes.map { it.name })
        val mine = reload(book).copy(meal = Meal.DINNER)
        assertEquals("今天吃什么", mine.action)
        assertEquals(setOf("未分类"), mine.active!!.dishes.single().groups)
        assertEquals("青椒肉丝", mine.active!!.dishes.single().name)
        val direct = FamilyLobby.upgrade(MenuBook.decode(raw), dishes, emptySet())
        assertEquals("今天吃什么", direct.action)
        assertTrue(direct.archive.isEmpty())
        assertEquals("今天吃什么", FamilyLobby.upgrade(MenuBook.decode(raw.replaceFirst("早餐","家里")), dishes, null).action)
    }

    @Test fun identicalNamesAreNotAnUpgradeSignalAndLegacyEmptyMenusSurvive() {
        val full = dishes.map(Food::title)
        val pool = Pool(Meal.BREAKFAST,"早餐",full)
        val saved = MenuBook(listOf(pool, Pool(Meal.LUNCH,"午餐",emptyList()),pool.copy(name="隔壁")))
        val migrated = FamilyLobby.upgrade(saved, dishes,null)
        assertEquals(full, migrated.active!!.dishes.map { it.name })
        assertTrue(migrated.archive.isEmpty())
        assertEquals(3, reload(migrated).menus.size)
        assertTrue(migrated.copy(meal=Meal.LUNCH).active!!.dishes.isEmpty())
        assertEquals("m0", migrated.active!!.dishes.first().model)
        assertEquals(setOf("未分类"), migrated.active!!.dishes.first().groups)
        val sample = MenuBook.decode("0\tAUTO\nBREAKFAST\t早餐\t" + full.joinToString("\t"))
        assertNull(FamilyLobby.upgrade(sample,dishes,null).active)
        val old = MenuBook.decode("2\tFINE\nBREAKFAST\t早餐\t茶叶蛋\nLUNCH\t午餐\t粉\nBREAKFAST\t赶车\t米粉")
        val user = FamilyLobby.upgrade(old,dishes,null)
        assertEquals("赶车", user.active!!.name)
        assertEquals("今天吃什么",user.action)
    }

    @Test fun upgradesHistoryEvenIfThereWasNeverAMenuPreference() {
        var calls = 0
        val unopened = migratedLobby(null, 13, dishes, null, null) { old, rows, count ->
            calls++
            assertTrue(old.pools.isEmpty())
            assertTrue(rows.isEmpty())
            assertEquals(0, count)
            rows
        }
        assertEquals(1, calls)
        assertEquals(Meal.LUNCH, unopened.meal)
        assertTrue(unopened.menus.isEmpty())
        assertEquals("挑几道午餐", unopened.action)
        val prior = MenuBook(listOf(Pool(Meal.DINNER, "晚饭", listOf("奶茶"))))
        val migrated = migratedLobby(prior.encode(), 9, dishes, emptySet(), 0) { _, rows, count ->
            assertEquals(0, count)
            rows.map { it.copy(presets = listOf(daily)) }
        }
        assertEquals(Meal.DINNER, migrated.meal)
        assertEquals(daily, migrated.active!!.presets.single())
    }
}
