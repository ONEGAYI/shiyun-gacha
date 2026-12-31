package com.suian.shiyungacha

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class LocalizeMenuTest {
    @get:Rule val temp = TemporaryFolder()
    private val base = MealMenu("home", Meal.BREAKFAST, "早茶", categoriesFor(Meal.BREAKFAST))

    private fun transfer(menu: MealMenu, library: PackLibrary = PackLibrary()): MenuParcel {
        val file = temp.newFile()
        MenuArchive.write(file.outputStream(), menu, library) { error("没有照片") }
        return MenuArchive.read(file, emptyList())
    }

    @Test fun receiverSingleChoiceBlocksPreviewAndCommitUntilTheUserAllowsBothLabels() = runBlocking {
        val dish = MenuDish("one", "虾饺", flavors = setOf("咸鲜", "清淡"))
        val file = transfer(base.copy(dishes = listOf(dish)).withLibrary(defaultGroups))
        val home = FamilyLobby().registerDefinitions(PackLibrary())
        val path = MealPath(TagCatalog(home).selection(PickerAxis.FLAVOR.id, single = true)!!)
        val state = MenuTransferState()
        state.pick(null) {}
        state.preview(path::previewImport) { file }
        assertTrue("应在确认前说明本机单选冲突", state.page is TransferPage.Failure)
        val error = state.page as TransferPage.Failure
        for (word in listOf("虾饺", "口味", "单选", "管理标签", "多选")) {
            assertTrue(word, error.message.contains(word))
        }
        assertNull(path.importCopy(file.menu))

        val retry = MealPath(TagCatalog(path.lobby).selection(PickerAxis.FLAVOR.id, single = false)!!)
        state.retry(error) {}
        state.preview(retry::previewImport) { file }
        val review = state.page as TransferPage.Preview
        val saved = retry.importCopy(review.parcel.menu)!!.lobby
        val reopened = MenuCodec.decode(MenuCodec.encode(saved)).active!!
        assertEquals(dish.flavors, transfer(reopened).menu.dishes.single().flavors)
    }

    @Test fun checkTheFinalLibraryEvenForOlderFilesWithoutExplicitGroups() {
        val home = FamilyLobby().registerDefinitions(PackLibrary())
        val dish = MenuDish("one", "虾饺", groups = setOf("主食", "点心"), flavors = setOf("咸鲜", "清淡"))
        val file = transfer(base.copy(dishes = listOf(dish)))
        val preview = MealPath(home).previewImport(file.menu)
        for (axis in listOf(PickerAxis.GROUP, PickerAxis.FLAVOR)) {
            val changed = MealPath(TagCatalog(home).selection(axis.id, single = true)!!)
            assertNull(axis.label, changed.importCopy(preview))
        }
    }

    private val cuisine = "china:facet/cuisine"
    private val cantonese = "china:tag/cantonese"
    private val food = "china:food/roll"
    private val group = DishFacet(cuisine, "菜系", mapOf(cantonese to "粤菜"), draw = true)
    private val plan = Combination("粤式早茶", mapOf("row" to 1), whole = TagRule(all = setOf(cantonese)),
        parts = mapOf("row" to TagRule(any = setOf(cantonese))), sameFacet = cuisine)

    private fun library(): PackLibrary {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            fun put(path: String, json: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(json.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"@china/tea","name":"早茶","version":"1.0.0","authors":["家人"]}""")
            put("assets/china/facet/cuisine.json", """{"name":"菜系"}""")
            put("assets/china/tag/cantonese.json", """{"name":"粤菜","facet":"$cuisine"}""")
            put("assets/china/food/roll/food.json", """{"name":"肠粉","tags":["$cantonese"]}""")
        }
        return PackLibrary(listOf(PackArchive.read(file)))
    }

    private fun share(library: PackLibrary): MealMenu {
        val dish = MenuDish("one", "肠粉", foodId = food, tagIds = setOf(cantonese),
            adoption = DishAdoption(food, library.presetValues(food)))
        return transfer(base.copy(dishes = listOf(dish), facets = listOf(group),
            presets = listOf(plan), selected = plan.name), library).menu
    }

    @Test fun receiverNamesAndPackIdsSurviveRestartComparisonAndResharing() {
        val pack = library()
        val file = share(pack)
        val home = FamilyLobby().registerDefinitions(pack)
        val named = TagCatalog(home).rename(cuisine, cantonese, "广府菜")!!
        for (receiver in listOf(named, TagCatalog(named).rename(cuisine, null, "地方风味")!!)) {
            val path = MealPath(receiver)
            val saved = path.importCopy(path.previewImport(file))!!.lobby
            val reopened = MenuCodec.decode(MenuCodec.encode(saved)).registerDefinitions(pack)
            assertFalse("同一个包不应提示餐品更新", reopened.hasDishUpdates(pack))
            assertEquals(receiver.tagLibrary, reopened.tagLibrary)
            val menu = reopened.active!!
            val forwarded = transfer(menu).menu
            for (copy in listOf(menu, forwarded)) {
                val actual = copy.facets.single { it.id == cuisine }
                assertEquals(receiver.tagLibrary.single { it.id == cuisine }.name, actual.name)
                assertEquals(mapOf(cantonese to "广府菜"), actual.tags)
                assertTrue(actual.draw)
                assertEquals(plan, copy.defaultCombination)
                assertEquals(setOf(cantonese), copy.dishes.single().tagIds)
                assertEquals(file.dishes.single().adoption, copy.dishes.single().adoption)
            }
        }
    }

    @Test fun aDifferentOwnerRemapsActualTagsAndConditionsButNotThePackBaseline() {
        val pack = library()
        val file = share(pack)
        val other = DishFacet("other", "店铺", mapOf(cantonese to "楼下"))
        val receiver = FamilyLobby(tagLibrary = defaultGroups + other)
        val saved = MealPath(receiver).importCopy(file)!!.lobby.active!!
        val again = transfer(saved).menu
        val key = again.facets.single { it.id == cuisine }.tags.keys.single()
        assertNotEquals(cantonese, key)
        assertEquals(setOf(key), again.dishes.single().tagIds)
        assertEquals(setOf(key), again.defaultCombination.whole.all)
        assertEquals(setOf(key), again.defaultCombination.parts.getValue("row").any)
        assertEquals(file.dishes.single().adoption, again.dishes.single().adoption)
        assertNull(again.comparePreset(again.dishes.single(), pack))
    }
}
