package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PickerSearchTest {
    @get:Rule val temp = TemporaryFolder()
    private val group = PickerAxis.GROUP.id
    private val categories = listOf(MenuCategory("old", "茶点"), MenuCategory("drink", "饮品"))
    private val roll = MenuDish("mine", "阿婆肠粉", groups = setOf("old"), flavors = setOf("咸鲜"),
        methods = setOf("蒸制"), ingredients = setOf("米谷", "肉类"), foodId = "house:food/roll")
    private val tea = MenuDish("hand", "奶茶", groups = setOf("drink"), flavors = setOf("香甜"))
    private val columns = PickerColumns(listOf(roll, tea), categories, PackLibrary().labels)

    @Test fun personalRowsMatchAllWordsOnTheSameDishButNotIds() {
        fun search(query: String) = columns.shelf(group, emptyMap(), query).shown
        assertEquals(listOf(roll), search("  肠   茶点　蒸制\t肉 咸鲜  "))
        assertTrue(search("HOUSE:Food/RoLL").isEmpty())
        assertEquals(listOf(tea), search("甜 奶"))
        assertTrue(search("肠粉 饮品").isEmpty())
        assertTrue(search("old").isEmpty())
        assertEquals(listOf(roll, tea), search(" \t　 "))
    }

    @Test fun labelsOutsideTheBuiltinChoicesStillFindAnUnpickedHandwrittenDish() {
        val custom = tea.copy(flavors = setOf("微甜"), methods = setOf("冷萃"), ingredients = setOf("乌龙"))
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories, listOf(roll, custom))
        val draft = EditBasket(menu, Combination(), writing = "写到一半").toggleDish(custom)
        val library = PackLibrary()
        val stock = draft.menu.stock(draft.looseDishes(), library)
        val tabs = PickerColumns(stock, categories, library.labels)
        assertEquals(listOf(custom), tabs.shelf(group, emptyMap(), "微甜 冷萃 乌龙").shown)
        assertTrue(tabs.shelf(group, emptyMap(), "香甜").shown.isEmpty())
        assertEquals(listOf(roll), draft.menu.dishes)
        assertEquals("写到一半", draft.writing)
    }

    @Test fun searchCountsIgnoreOnlyTheActiveFilterAndAnEmptyResultDoesNotInvalidateIt() {
        val milk = tea.copy(id = "milk", name = "牛奶")
        val tabs = PickerColumns(listOf(roll, tea, milk), categories, PackLibrary().labels)
        val flavor = PickerAxis.FLAVOR.id
        val filters = mapOf(group to "drink", flavor to "shiyun:tag/sweet")
        val empty = tabs.shelf(group, filters, "肠粉")
        assertTrue(empty.shown.isEmpty())
        assertEquals(0, empty.count(null))
        val choices = tabs.shelf(group, filters - flavor, "茶")
        assertEquals(2, choices.count(null))
        assertEquals(1, choices.count("old"))
        assertEquals(1, choices.count("drink"))
        assertEquals(listOf(tea), choices.shown)
        assertEquals(listOf(tea), tabs.shelf(flavor, filters, "茶").shown)
        assertEquals(listOf(tea, milk), tabs.shelf(group, filters, "").shown)
    }

    private fun rollLibrary(): PackLibrary {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            fun put(path: String, json: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(json.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"@house/food","name":"早餐","version":"1.0.0","authors":["家人"]}""")
            put("assets/house/facet/region.json", """{"name":"菜系"}""")
            put("assets/house/tag/south.json", """{"facet":"house:facet/region","name":"广府"}""")
            put("assets/house/food/roll/food.json", """{"name":"鲜虾肠粉","aliases":["布拉粉"],"tags":["house:tag/south"]}""")
        }
        return PackLibrary(listOf(PackArchive.read(file)))
    }

    @Test fun onlyFreshLibraryCandidatesMatchAliasesIdsAndPackageTagsEvenWithALocallyHiddenTab() {
        val library = rollLibrary()
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories, listOf(roll, tea))
        val layout = PickerLayout(hidden = setOf("house:facet/region"))
        val stock = menu.stock(library = library)
        val fresh = stock.single { it.name == "鲜虾肠粉" }
        val tabs = PickerColumns(stock, categories, library.labels, layout, library.foods)
        fun search(query: String) = tabs.shelf(group, emptyMap(), query).shown
        assertEquals(listOf(fresh), search("菜系"))
        assertEquals(listOf(fresh), search("广府"))
        assertEquals(listOf(fresh), search("布拉粉 鲜虾 HOUSE:Food/RoLL"))
        assertEquals(listOf(roll), search("阿婆 茶点"))
        for (word in listOf("广府", "鲜虾", "布拉粉", "house:food/roll")) {
            assertTrue(word, search("阿婆 $word").isEmpty())
        }
        assertEquals(listOf(roll, tea), menu.dishes)
    }

    @Test fun personalTagsAreIndependentEvenWithTheLibraryNameAndAfterUnchecking() {
        val library = rollLibrary()
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories)
        val fresh = menu.stock(library = library).single()
        val mine = fresh.copy(tagIds = emptySet(), groups = setOf("drink"))
        val extra = roll.copy(tagIds = setOf("house:tag/south"), adoption = DishAdoption())
        for (rows in listOf(menu.copy(dishes = listOf(mine, extra)).stock(library = library),
            menu.copy(dishes = listOf(extra)).stock(listOf(mine), library))) {
            val tabs = PickerColumns(rows, categories, library.labels, foods = library.foods)
            assertEquals(2, rows.size)
            assertEquals(listOf(mine), tabs.shelf(group, emptyMap(), "鲜虾 饮品").shown)
            assertTrue(tabs.shelf(group, emptyMap(), "布拉粉").shown.isEmpty())
            assertTrue(tabs.shelf(group, emptyMap(), "house:food/roll").shown.isEmpty())
            assertEquals(listOf(extra), tabs.shelf(group, emptyMap(), "广府").shown)
            val region = "house:facet/region"
            val shelf = tabs.shelf(region, mapOf(region to "house:tag/south"))
            assertEquals(listOf(extra), shelf.shown)
            assertEquals(1, shelf.count(UNTAGGED))
        }
    }

    @Test fun renamedGlobalTagsUseTheirStoredIdsAndDisabledGroupsStayOutOfPersonalSearch() {
        val library = rollLibrary()
        val region = DishFacet("house:facet/region", "家乡", mapOf("house:tag/south" to "岭南"))
        val custom = DishFacet("mine", "花费", mapOf("affordable" to "实惠"))
        val flavor = DishFacet(PickerAxis.FLAVOR.id, "偏好", mapOf("shiyun:tag/savory" to "咸口"))
        val mine = roll.copy(tagIds = setOf("house:tag/south", "affordable"))
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories, listOf(mine, tea),
            facets = listOf(custom, region, flavor))
        fun tabs(menu: MealMenu) = PickerColumns(menu.stock(library = library), categories, library.labels,
            foods = library.foods, facets = menu.tagFacets())
        val enabled = tabs(menu)
        assertEquals("家乡", enabled.visible.getValue(region.id).label)
        assertEquals("岭南", enabled.visible.getValue(region.id).choices["house:tag/south"])
        assertEquals("偏好", enabled.visible.getValue(flavor.id).label)
        assertEquals(listOf(mine), enabled.shelf(group, emptyMap(), "阿婆 岭南 实惠 咸口").shown)
        for (old in listOf("广府", "咸鲜", "affordable")) {
            assertTrue(old, enabled.shelf(group, emptyMap(), "阿婆 $old").shown.isEmpty())
        }
        val filters = mapOf(custom.id to "affordable", region.id to "house:tag/south")
        assertEquals(listOf(mine), enabled.shelf(group, filters).shown)
        val hidden = tabs(menu.copy(facets = listOf(custom, region.copy(enabled = false), flavor)))
        assertFalse(region.id in hidden.visible)
        assertEquals(filters - region.id, hidden.valid(filters))
        assertEquals(listOf(mine), hidden.shelf(group, filters).shown)
        assertTrue(hidden.shelf(group, emptyMap(), "岭南").shown.isEmpty())
        assertEquals(listOf("鲜虾肠粉"), hidden.shelf(group, emptyMap(), "广府").shown.map { it.name })
    }

    @Test fun disablingEveryFacetKeepsUnfilteredBrowsingAndNameSearch() {
        val library = PackLibrary()
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories, listOf(roll, tea))
        val tabs = PickerColumns(menu.dishes, categories, library.labels,
            facets = menu.tagFacets().map { it.copy(enabled = false) })
        val filters = mapOf(group to "drink")
        assertTrue(tabs.visible.isEmpty())
        assertTrue(tabs.valid(filters).isEmpty())
        assertEquals(listOf(roll, tea), tabs.shelf(group, filters).shown)
        assertEquals(listOf(tea), tabs.shelf(group, filters, "奶茶").shown)
        assertTrue(tabs.shelf(group, filters, "饮品").shown.isEmpty())
        assertTrue(tabs.shelf(group, filters, "香甜").shown.isEmpty())
        assertEquals("手写菜名", library.pickerCaption(tea, false, tabs, tabs.active(null), emptyMap()))
    }
}
