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

    @Test fun allWordsMustMatchTheSameDishAcrossDisplayedFieldsAndFoodId() {
        fun search(query: String) = columns.shelf(group, emptyMap(), query).shown
        assertEquals(listOf(roll), search("  肠   茶点　蒸制\t肉 咸鲜  HOUSE:Food/RoLL  "))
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

    @Test fun extensionTitlesAndTagsFindOnlyBoundDishesEvenWhenTheirTabIsHidden() {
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
        val library = PackLibrary(listOf(PackArchive.read(file)))
        val menu = MealMenu("a", Meal.BREAKFAST, "早茶", categories, listOf(roll, tea))
        val layout = PickerLayout(hidden = setOf("house:facet/region"))
        val tabs = PickerColumns(menu.stock(library = library), categories, library.labels, layout, library.foods)
        assertEquals(listOf(roll), tabs.shelf(group, emptyMap(), "菜系").shown)
        assertEquals(listOf(roll), tabs.shelf(group, emptyMap(), "广府 阿婆").shown)
        assertSame(roll, tabs.shelf(group, emptyMap(), "布拉粉 鲜虾").shown.single())
        assertEquals(listOf(roll, tea), menu.dishes)
    }
}
