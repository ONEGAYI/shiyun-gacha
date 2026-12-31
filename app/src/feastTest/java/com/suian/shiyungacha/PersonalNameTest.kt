package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PersonalNameTest {
    @get:Rule val temp = TemporaryFolder()
    private val id = "shiyun:food/egg"
    private val egg = MenuDish("tea_egg", "茶叶蛋", "tea_egg")
    private val hand = MenuDish("mine", "卤蛋")
    private val menu = MealMenu("our", Meal.BREAKFAST, "早餐", categoriesFor(Meal.BREAKFAST), listOf(egg, hand))

    private fun pack(name: String?, category: String = "蛋品", ink: String? = null, key: String = "base"): ResourcePack {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            fun put(path: String, value: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(value.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"@test/$key","name":"早餐","version":"1.0.0","authors":["甲"]}""")
            if (name != null) put("assets/shiyun/food/egg/food.json", """{"name":"$name","categories":["$category"]}""")
            if (ink != null) put("assets/shiyun/food/egg/lettering.png", ink)
        }
        // 以不同字节区分题字来源，不依赖 Android 位图解码。
        return PackArchive.read(file) { _, _ -> }
    }

    @Test fun namingAnOldZipDishOfflineSurvivesASameNamePackAndTheNextUpdate() {
        val zip = temp.newFile()
        MenuArchive.write(zip.outputStream(), menu, LegacyFoods.menuZipV1) { error("没有照片") }
        val old = MenuArchive.read(zip, emptyList()).menu
        val draft = FamilyLobby().save(old).begin().writeDish(old.dishes.first())
        assertNull(draft.typeDishName("卤蛋").acceptDish())
        val edited = draft.typeDishName("自家卤蛋").acceptDish()!!
        val saved = FamilyLobby().save(edited.menu).edit(edited.toggleDish(edited.menu.dishes.first()))
        val offline = MenuCodec.decode(MenuCodec.encode(saved))
        val v2 = temp.newFile()
        MenuArchive.write(v2.outputStream(), offline.active!!, PackLibrary()) { error("没有照片") }
        val shared = MenuArchive.read(v2, emptyList()).menu
        val match = PackLibrary(listOf(pack("自家卤蛋", "蛋品")))
        val update = PackLibrary(listOf(pack("五香卤蛋", "点心")))
        val restored = offline.save(shared).followPacks(match)
        val next = MenuCodec.decode(MenuCodec.encode(restored)).followPacks(update)
        for (copy in next.menus) {
            assertEquals(listOf("自家卤蛋", "卤蛋"), copy.dishes.map { it.name })
            assertEquals(id, copy.dishes.first().foodId)
            assertEquals("tea_egg", copy.dishes.first().model)
            assertTrue(copy.dishes.last().isHandwritten)
        }
        assertEquals("自家卤蛋", next.latestDraft!!.looseDishes().single().name)
        assertTrue(restored.dishUpdates(match).isEmpty())
        val updates = next.dishUpdates(update)
        assertEquals(2, updates.size)
        for (row in updates) {
            assertTrue(row.fields.single { it.key == "name" }.personal)
            assertFalse("name" in row.defaults)
            assertEquals(setOf("蛋品"), row.fields.single { it.key == "menu.category" }.before)
        }
        assertEquals("茶叶蛋", old.followPacks(update).dishes.first().name)
    }

    @Test fun acceptingAnOpenEditDoesNotRestoreOldSourceHints() {
        val editing = EditBasket(menu, Combination()).writeDish(egg).copy(writing = "妈妈的卤蛋")
        val library = PackLibrary(listOf(pack("茶叶蛋", "蛋品")))
        val refreshed = egg.followPacks(library).rememberSource(library)
        val next = editing.copy(menu = menu.copy(dishes = listOf(refreshed, hand))).acceptDish()!!
        val saved = next.menu.dishes.first()
        assertEquals("妈妈的卤蛋", saved.name)
        assertEquals("@test/base", saved.reference?.source?.id)
        assertEquals(setOf("蛋品"), saved.packCategories)
    }

    @Test fun aNewDefinitionCannotDisplayOldNamesFromTheLayerBelow() {
        val base = pack("茶叶蛋", ink = "旧题字")
        val newer = pack("卤蛋", key = "new")
        val brush = pack(null, ink = "方印", key = "brush")
        assertEquals("旧题字", PackLibrary(listOf(base)).lettering(id)!!.decodeToString())
        assertNull(PackLibrary(listOf(newer, base)).lettering(id))
        assertEquals("方印", PackLibrary(listOf(brush, newer, base)).lettering(id)!!.decodeToString())
    }

    @Test fun aPreviouslyEditedLegacyRowIsNotAnOriginalEvenWhenItsFirstPackHasThatName() {
        val mine = egg.copy(name = "卤蛋")
        val match = PackLibrary(listOf(pack("卤蛋")))
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val local = mine.followPacks(match)
        assertEquals("卤蛋", local.followPacks(update).name)
        val lobby = FamilyLobby().save(menu.copy(dishes = listOf(local))).followPacks(update)
        val row = lobby.dishUpdates(update).single()
        assertTrue(row.fields.single { it.key == "name" }.personal)
        val accepted = lobby.resolveDishUpdate(row, setOf("name"))
        assertEquals("五香卤蛋", accepted.active!!.dishes.single().name)
    }

    @Test fun editingOnlyTagsDoesNotPinTheNameButRenamingWithoutALegacyKeyDoes() {
        val row = MenuDish("local", "茶叶蛋", foodId = id)
        val draft = EditBasket(menu.copy(dishes = listOf(row)), Combination())
            .writeDish(row.copy(flavors = setOf("浓香")))
        val original = PackLibrary(listOf(pack("茶叶蛋")))
        val match = PackLibrary(listOf(pack("卤蛋")))
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val plain = FamilyLobby().save(draft.acceptDish()!!.menu).followPacks(original).followPacks(update)
        assertEquals("茶叶蛋", plain.active!!.dishes.single().name)
        assertTrue("name" in plain.dishUpdates(update).single().defaults)
        val named = FamilyLobby().save(draft.typeDishName("卤蛋").acceptDish()!!.menu)
            .followPacks(match).followPacks(update)
        assertFalse("name" in named.dishUpdates(update).single().defaults)
        assertEquals("卤蛋", named.active!!.dishes.single().name)
        assertEquals(setOf("浓香"), named.active!!.dishes.single().flavors)
    }

    @Test fun anUnfinishedTagEditOnAV1ImportAllowsConfirmingOnlyTheNewNameAfterRestocking() {
        val zip = temp.newFile()
        MenuArchive.write(zip.outputStream(), menu, LegacyFoods.menuZipV1) { error("没有照片") }
        val old = MenuArchive.read(zip, emptyList()).menu
        val lobby = FamilyLobby().save(old)
        val opened = lobby.begin().writeDish(old.dishes.first())
        val tagged = opened.writeDish(PickerAxis.FLAVOR.toggle(opened.inputDish(), "浓香"))
        val paused = MenuCodec.decode(MenuCodec.encode(lobby.edit(tagged)))
        val original = PackLibrary(listOf(pack("茶叶蛋")))
        val resumed = MenuCodec.decode(MenuCodec.encode(paused.followPacks(original)))
        val saved = resumed.save(resumed.begin().acceptDish()!!.menu)
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val offered = saved.followPacks(update)
        assertEquals("茶叶蛋", offered.active!!.dishes.first().name)
        val row = offered.dishUpdates(update).single()
        assertEquals(setOf("name"), row.defaults)
        val after = offered.resolveDishUpdate(row, row.defaults).active!!.dishes.first()
        assertEquals("五香卤蛋", after.name)
        assertEquals(setOf("浓香"), after.flavors)
    }

    @Test fun typedNameMatchingANewPackStaysPersonalUntilTheUserChoosesThatField() {
        val draft = EditBasket(menu, Combination()).writeDish(egg).typeDishName("自家卤蛋")
        val match = PackLibrary(listOf(pack("自家卤蛋")))
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val saved = FamilyLobby().save(menu).edit(draft).followPacks(match)
        val reopened = MenuCodec.decode(MenuCodec.encode(saved)).followPacks(match).begin()
        val typed = reopened.writeDish(PickerAxis.FLAVOR.toggle(reopened.inputDish(), "浓香"))
        val mine = typed.followPacks(update)
        assertEquals("茶叶蛋", mine.menu.dishes.first().name)
        assertEquals("自家卤蛋", mine.writing)
        val next = saved.save(mine.acceptDish()!!.menu).followPacks(update)
        assertEquals("自家卤蛋", next.active!!.dishes.first().name)
        val row = next.dishUpdates(update).single()
        assertFalse("name" in row.defaults)
        val follow = next.resolveDishUpdate(row, setOf("name")).active!!.dishes.first()
        assertEquals("五香卤蛋", follow.name)
        assertEquals(setOf("浓香"), follow.flavors)
    }

    @Test fun aPersonalTitleStaysOnTheOriginalTrayAndInHistoryAfterResumingWithAnotherPack() {
        val original = PackLibrary(listOf(pack("茶叶蛋", ink = "茶叶蛋")))
        val updated = PackLibrary(listOf(pack("五香卤蛋", ink = "五香卤蛋")))
        val draft = EditBasket(menu.copy(dishes = listOf(egg)), Combination()).followPacks(original)
        val mine = draft.writeDish(draft.menu.dishes.single()).copy(writing = "妈妈的卤蛋").acceptDish()!!.menu
        val file = File(temp.root, "meal.json")
        val table = DiningTable.serve(MealLedger(file), mine, Combination(), TableRules(), Quality.AUTO,
            library = original)!!
        val key = table.state.wall.single()
        val face = DishCard.face(key)!!
        assertEquals("妈妈的卤蛋", face.title)
        assertEquals(id, face.foodId)
        assertNull(original.lettering(id, face.title))
        val ledger = MealLedger(file)
        val changedMenu = menu.followPacks(updated)
        val resumed = DiningTable.resume(ledger, changedMenu, TableRules(), Quality.AUTO, updated)!!
        assertEquals(key, resumed.state.wall.single())
        assertNull(updated.lettering(id, face.title))
        assertTrue(resumed.confirm())
        val record = MealLedger(file).record(resumed.stamp!!)!!
        assertEquals("妈妈的卤蛋", record.dishes.single().name)
        assertEquals("tea_egg", record.order!!.seats.single().model)
    }
}
