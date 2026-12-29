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
        val edited = draft.copy(writing = "卤蛋").acceptDish()!!
        val saved = FamilyLobby().save(edited.menu).edit(edited.toggleDish(edited.menu.dishes.first()))
        val offline = MenuCodec.decode(MenuCodec.encode(saved))
        val v2 = temp.newFile()
        MenuArchive.write(v2.outputStream(), offline.active!!, PackLibrary()) { error("没有照片") }
        val shared = MenuArchive.read(v2, emptyList()).menu
        val match = PackLibrary(listOf(pack("卤蛋", "蛋品")))
        val update = PackLibrary(listOf(pack("五香卤蛋", "点心")))
        val restored = offline.save(shared).followPacks(match)
        val next = MenuCodec.decode(MenuCodec.encode(restored)).followPacks(update)
        for (copy in next.menus) {
            assertEquals(listOf("卤蛋", "卤蛋"), copy.dishes.map { it.name })
            assertEquals(id, copy.dishes.first().foodId)
            assertEquals("tea_egg", copy.dishes.first().model)
            assertTrue(copy.dishes.last().isHandwritten)
        }
        assertEquals("卤蛋", next.latestDraft!!.looseDishes().single().name)
        assertTrue(restored.categoryChanges(match).isEmpty())
        assertEquals(listOf(setOf("蛋品"), setOf("蛋品")), next.categoryChanges(update).map { it.before })
        assertEquals("五香卤蛋", old.followPacks(update).dishes.first().name)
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
        val draft = EditBasket(menu.copy(dishes = listOf(local)), Combination())
        val restored = draft.writeDish(local.copy(packName = "卤蛋")).acceptDish()!!
        assertEquals("五香卤蛋", restored.menu.followPacks(update).dishes.single().name)
    }

    @Test fun editingOnlyTagsDoesNotPinTheNameButRenamingWithoutALegacyKeyDoes() {
        val row = MenuDish("local", "茶叶蛋", foodId = id)
        val draft = EditBasket(menu.copy(dishes = listOf(row)), Combination())
            .writeDish(row.copy(flavors = setOf("浓香")))
        val original = PackLibrary(listOf(pack("茶叶蛋")))
        val match = PackLibrary(listOf(pack("卤蛋")))
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val plain = draft.acceptDish()!!.menu.followPacks(original).followPacks(update)
        assertEquals("五香卤蛋", plain.dishes.single().name)
        val named = draft.copy(writing = "卤蛋").acceptDish()!!.menu.followPacks(match).followPacks(update)
        assertEquals("卤蛋", named.dishes.single().name)
        assertEquals(setOf("浓香"), named.dishes.single().flavors)
    }

    @Test fun anUnfinishedTagEditOnAV1ImportStillFollowsTheNameAfterRestocking() {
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
        val after = saved.followPacks(update).active!!.dishes.first()
        assertEquals("五香卤蛋", after.name)
        assertEquals(setOf("浓香"), after.flavors)
    }

    @Test fun typedNameMatchingANewPackStaysPersonalUnlessTheDraftExplicitlyRestoresIt() {
        val draft = EditBasket(menu, Combination()).writeDish(egg).copy(writing = "卤蛋")
        val match = PackLibrary(listOf(pack("卤蛋")))
        val update = PackLibrary(listOf(pack("五香卤蛋")))
        val saved = FamilyLobby().save(menu).edit(draft).followPacks(match)
        val reopened = MenuCodec.decode(MenuCodec.encode(saved)).followPacks(match).begin()
        val typed = reopened.writeDish(PickerAxis.FLAVOR.toggle(reopened.inputDish(), "浓香"))
        val restored = typed.writeDish(typed.inputDish().copy(name = "卤蛋", packName = "卤蛋"))
        val mine = typed.followPacks(update)
        assertEquals("五香卤蛋", mine.menu.dishes.first().name)
        assertEquals("卤蛋", mine.writing)
        assertEquals("卤蛋", mine.acceptDish()!!.menu.followPacks(update).dishes.first().name)
        val follow = restored.followPacks(update).acceptDish()!!.menu.dishes.first()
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
