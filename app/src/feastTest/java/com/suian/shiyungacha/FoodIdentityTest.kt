package com.suian.shiyungacha

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.io.IOException
import java.time.ZoneOffset

class FoodIdentityTest {
    @get:Rule val temp = TemporaryFolder()
    private val file get() = File(temp.root, "dining.json")
    private fun restart() = MealLedger(file, { 1000L }, { ZoneOffset.UTC })
    private fun reload(lobby: FamilyLobby) = MenuCodec.decode(MenuCodec.encode(lobby))
    private fun fixture(name: String) = requireNotNull(javaClass.getResource("/legacy-food/$name")).readText()

    @Test fun onlyTheOldNameOnlyBookUsesTheOriginalTwentyNames() {
        val factory = "糯米烧卖 葱香花卷 水晶虾饺 奶黄流沙包 豆浆油条 葱油饼 煎饼果子 肉夹馍 热干面 鲜肉小馄饨 " +
            "皮蛋瘦肉粥 胡辣汤 粢饭团 鸡蛋三明治 玉米红薯 鲜果燕麦酸奶杯 鲜肉包 水蒸蛋 茶叶蛋 豆浆"
        val v1 = "1\tAUTO\nBREAKFAST\t早餐\t" + factory.replace(' ', '\t') +
            "\nDINNER\t家里\t红烧肉饭\t茶叶蛋"
        val old = FamilyLobby.upgrade(MenuBook.decode(v1), FamilyMeals.catalog, null)
        assertEquals(setOf("legacy-0"), old.archive)
        assertEquals(listOf("old-1-0", "tea_egg"), old.active!!.dishes.map { it.id })
        val local = JSONObject(MenuCodec.encode(old)).getJSONArray("menus").getJSONObject(1).getJSONArray("dishes")
        assertTrue(local.getJSONObject(0).isNull("foodId"))
        assertEquals("shiyun:food/egg", local.getJSONObject(1).optString("foodId"))

        val v3 = """{"scene":"DINNER","quality":"AUTO","rules":{},"choices":{},"drafts":[],"tuning":[],
            "menus":[{"id":"mine","meal":"DINNER","name":"我家","categories":[],"plans":[],"dishes":[
                {"id":"braise","name":"红烧肉饭","model":"braise"},
                {"id":"tea_egg","name":"茶叶蛋","model":"tea_egg"},
                {"id":"pen","name":"茶叶蛋","photo":"mine.jpg"}]}]}"""
        val state = MenuCodec.decode(v3)
        val dishes = JSONObject(MenuCodec.encode(state)).getJSONArray("menus").getJSONObject(0).getJSONArray("dishes")
        assertEquals("shiyun:food/braise", dishes.getJSONObject(0).optString("foodId"))
        assertEquals("shiyun:food/egg", dishes.getJSONObject(1).optString("foodId"))
        assertTrue(dishes.getJSONObject(2).isNull("foodId"))
        assertEquals(listOf("braise", "tea_egg", "pen"), state.active!!.dishes.map { it.id })
        assertEquals("mine.jpg", state.active!!.dishes.last().photo)
    }

    @Test fun everyOriginalModelHasOneFrozenReferenceAndUnknownKeysAreNotClaimed() {
        val models = ("shaomai huajuan har_gow lava_bun soy_cruller scallion_pie jianbing roujiamo " +
            "hot_noodles wontons congee hulatang rice_roll sandwich corn_yam yogurt buns custard tea_egg soy_milk braise")
            .split(' ')
        assertEquals(models, LegacyFoods.menuZipV1.map { it.key })
        val library = PackLibrary(listOf(temp.baseDefinitions()))
        val empty = FamilyLobby().begin().menu
        val rows = empty.stock(library = library)
        val items = empty.copy(dishes = LegacyFoods.menuZipV1.map { MenuDish(it.key, it.title, it.key) })
            .stock(library = library)
        assertEquals(21, items.size)
        assertEquals(21, rows.size)
        assertEquals(21, items.mapNotNull { it.foodId }.distinct().size)
        for (key in models) {
            val dish = items.single { it.id == key }
            assertEquals(key, dish.model)
            assertEquals(if (key == "tea_egg") "shiyun:food/egg" else "shiyun:food/$key", dish.foodId)
            val fresh = rows.single { it.id == key }
            assertEquals(dish.foodId, fresh.foodId)
            assertNull(fresh.model)
        }
        assertNull(MenuDish("pen", "茶叶蛋", model = "unknown").foodId)
    }

    @Test fun pickingAgainRestoresTheSameLocalRowWithoutDisturbingAnUnfinishedPhoto() {
        val a = MenuDish("local-a", "家里的烧卖", groups = setOf("点心"), flavors = setOf("香甜"),
            foodId = "shiyun:food/shaomai")
        val b = MenuDish("tea_egg", "茶叶蛋", groups = setOf("蛋品"), foodId = "shiyun:food/egg")
        val plan = Combination("周末", mapOf("点心" to 2))
        val menu = MealMenu("home", Meal.BREAKFAST, "慢慢吃", categoriesFor(Meal.BREAKFAST),
            listOf(a, b), listOf(plan), plan.name)
        val home = FamilyLobby().save(menu)
        val hand = MenuDish("", "糯米", photo = "half.jpg")
        val edited = b.copy(groups = setOf("饮品", "蛋品"))
        val draft = home.begin().toggleDish(a).writeDish(hand).writeDish(edited)
        val opened = reload(home.edit(draft))
        assertEquals(menu, opened.active)
        val accepted = opened.begin().acceptDish()!!
        assertEquals(listOf(edited), accepted.menu.dishes)
        assertEquals(hand, accepted.inputDish())
        val continued = accepted.copy(writing = "糯米烧卖").acceptDish()!!
        val stock = continued.menu.stock(continued.looseDishes(), PackLibrary(listOf(temp.baseDefinitions())))
        val saved = continued.toggleDish(stock.single { it.id == a.id })
        assertTrue(stock.any { it.foodId == a.foodId && it.id != a.id && it.name == "糯米烧卖" })
        assertEquals(a, saved.menu.dishes.last())
        assertFalse(saved.menu.dishes.last().isHandwritten)
        assertEquals("half.jpg", saved.menu.dishes[1].photo)
        assertTrue(saved.menu.dishes[1].isHandwritten)
        assertEquals(plan, saved.menu.defaultCombination)
        assertEquals(menu, reload(opened.edit(saved)).active)
        val onlyA = menu.copy(dishes = listOf(a))
        val order = Recipe(onlyA, Combination(), TableRules()).draw()!!
        assertTrue(restart().replace(null, order))
        assertEquals(a.foodId, restart().order(menu.id)!!.seats.single().foodId)
    }

    @Test fun firstCatalogLoadKeepsMenuSpecificNamesAndAllCategoryReferences() {
        val old = MenuCodec.decode(fixture("family.menu.3.json"))
        val amount = PortionEdit.from(old.active!!.defaultCombination)
        val withTuning = old.tune("home", amount).tune(FamilyLobby.editorKey("home"), amount)
        val packs = PackLibrary()
        val seeded = withTuning.registerDefinitions(packs).followPacks(packs)
        val book = reload(seeded).registerDefinitions(packs)
        assertEquals(seeded, book)
        val menu = book.active!!
        val tea = menu.categories.single { it.name == "茶点" }.id
        val away = book.choose("away").active!!
        assertNotEquals(tea, away.categories.single { it.name == "点心" }.id)
        assertEquals("茶点", book.tagLibrary.single { it.id == PickerAxis.GROUP.id }.tags[tea])
        assertEquals(setOf(tea), menu.dishes.last().groups)
        assertEquals(mapOf("主食" to 1, tea to 2), menu.defaultCombination.counts)
        val draft = book.begin()
        assertEquals(menu.categories, draft.menu.categories)
        assertEquals(menu.defaultCombination, draft.plan)
        assertEquals(setOf("主食", tea), draft.inputDish().groups)
        assertEquals(setOf(tea), draft.menu.dishes.first().groups)
        assertTrue(book.tuning.values.all { it.counts == menu.defaultCombination.counts })

        file.writeText(fixture("dining.json"))
        val ledger = restart()
        val previous = ledger.order(menu.id)
        val table = DiningTable.resume(ledger, menu, book.rules, book.quality)!!
        assertTrue(table.redraw())
        assertEquals(menu.defaultCombination, ledger.order(menu.id)!!.plan)
        assertTrue(table.restore())
        assertEquals(previous, ledger.order(menu.id))
    }

    @Test fun oldPhotosDraftsAndConfirmedOrdersRemainLocalToEachOfThreeMenusAcrossRestarts() {
        val lobby = reload(MenuCodec.decode(fixture("family.menu.3.json")))
        val menu = lobby.active!!
        assertEquals(listOf("shaomai", "pen", "photo"), menu.dishes.map { it.id })
        assertEquals(listOf("糯米烧卖", "糯米烧卖（2）", "糯米烧卖（3）"), menu.dishes.map { it.name })
        assertEquals(listOf("shiyun:food/shaomai", null, null), menu.dishes.map { it.foodId })
        assertEquals(setOf("香甜"), menu.dishes.first().flavors)
        assertEquals("三笼", menu.selected)
        assertEquals(mapOf("主食" to 1, "点心" to 2), menu.defaultCombination.counts)
        assertTrue(lobby.choose("empty").active!!.dishes.isEmpty())

        val draft = lobby.begin().acceptDish()!!
        assertEquals(setOf("主食", "点心"), draft.menu.dishes.first().groups)
        assertEquals("春", draft.writing)
        assertEquals("40000000-0000-4000-8000-000000000002.jpg", draft.inputDish().photo)
        val previous = draft.looseDishes().single()
        assertEquals(menu.dishes.first(), previous)
        assertNull(draft.pickDish(previous, PackLibrary()))
        val restored = draft.pickDish(previous, PackLibrary(), "自家糯米烧卖")!!
        assertEquals(previous.copy(name = "自家糯米烧卖"), restored.menu.dishes.last())

        val zip = temp.newFile("menu.zip")
        MenuArchive.write(zip.outputStream(), menu, LegacyFoods.menuZipV1) { byteArrayOf(1, 2, 3) }
        val imported = MenuArchive.read(zip, emptyList()).menu
        assertEquals(3, setOf(menu.id, "away", imported.id).size)
        assertEquals(menu.dishes.map { it.foodId }, imported.dishes.map { it.foodId })
        val after = reload(lobby.edit(restored).save(imported.copy(name = "副本")))
        assertEquals(menu, after.choose("home").active)
        assertEquals(setOf("点心"), after.choose("away").active!!.dishes.single().groups)

        // 菜单已重新写过，餐桌仍是未带 foodId 的旧文件。
        file.writeText(fixture("dining.json"))
        val stamp = 1798502400000L
        fun ledger() = MealLedger(file, { stamp + 1000 }, { ZoneOffset.UTC })
        val active = ledger()
        assertEquals(setOf("shaomai"), active.recent(menu.id, lobby.rules))
        assertTrue(active.recent("away", lobby.rules).isEmpty())
        assertTrue(active.recent(imported.id, lobby.rules).isEmpty())
        val order = active.order(menu.id)!!
        assertEquals(listOf("shaomai", "photo", "pen"), order.seats.map { it.dishId })
        assertEquals(List(3) { "糯米烧卖" }, order.seats.map { it.name })
        assertEquals(menu.defaultCombination, order.plan)
        assertEquals(listOf("主食", "茶点", "茶点"), order.seats.map { it.category })
        assertEquals("shiyun:food/shaomai", order.seats.first().foodId)
        val table = DiningTable.resume(active, menu, lobby.rules, lobby.quality)!!
        assertFalse(table.reveal)
        assertEquals("40000000-0000-4000-8000-000000000001.jpg", DishCard.photo(table.state.wall[1]))
        assertTrue(table.confirm())
        val saved = ledger()
        assertNull(saved.order(menu.id))
        assertEquals(order, saved.record(stamp + 1000)!!.order)
        assertEquals(listOf(JournalDish("主食", "糯米烧卖", 3)), saved.record(stamp)!!.dishes)
        assertEquals(listOf(JournalDish("茶点", "糯米", 4)), saved.draft(stamp))
    }

    @Test fun retryAfterCommittingTheTableKeepsOneSoyMilkAndNeverResurrectsConfirmedMeals() {
        val raw = "0\tAUTO\nBREAKFAST\t我家\t豆浆"
        val legacy = mapOf("pending.0" to "0:1:soy_milk\n$raw", "meal:7" to "\n早饭\n饮品 · 豆浆")
        fun upgrade(interrupt: Boolean): FamilyLobby {
            val ledger = restart()
            return migratedLobby(raw, 8, FamilyMeals.catalog, null, 1) { book, menus, count ->
                val migrated = ledger.migrate(book, menus, count, legacy)
                if (interrupt) throw IOException("模拟写完 dining.json 后、写入菜单前中断")
                migrated
            }
        }
        assertThrows(IOException::class.java) { upgrade(true) }
        val order = restart().order("legacy-0")!!
        val seat = JSONObject(file.readText()).getJSONArray("pending").getJSONObject(0)
            .getJSONArray("seats").getJSONObject(0)
        assertEquals("shiyun:food/soy_milk", seat.optString("foodId"))
        val menu = reload(upgrade(false)).active!!
        val ledger = restart()
        assertEquals(order, ledger.order(menu.id))
        assertEquals("soy_milk", menu.dishes.single().id)
        assertEquals("shiyun:food/soy_milk", menu.dishes.single().foodId)
        val rules = TableRules(repeat = RepeatRule.FREE, recent = true)
        assertTrue(ledger.recent(menu.id, rules).isEmpty())
        val table = DiningTable.resume(ledger, menu, rules, Quality.AUTO)!!
        assertFalse(table.state.canSwap(0))
        assertFalse(table.swap(0, true))
        assertTrue(table.confirm())
        assertEquals(menu, upgrade(false).active)
        val after = restart()
        assertNull(after.order(menu.id))
        assertEquals(listOf(7L, 1000L), after.history().map { it.stamp })
        assertEquals(setOf("soy_milk"), after.recent(menu.id, rules))
        assertTrue(after.recent("another", rules).isEmpty())
    }
}
