package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class VariantShelfTest {
    private val library = PackLibrary()
    private val group = PickerAxis.GROUP.id
    private val shop = DishFacet("shop", "店铺", mapOf("canteen" to "食堂", "nearby" to "楼下"))
    private val size = DishFacet("size", "分量", mapOf("small" to "小份", "large" to "大份"))
    private val service = DishFacet("service", "用餐方式", mapOf("here" to "堂食", "away" to "外卖"))
    private val noodles = MenuDish("n", "牛肉面", groups = setOf("main"), flavors = setOf("咸鲜"),
        priceFen = 1500, defaultVariantId = "regular", variants = listOf(
            DishVariant("small-bowl", setOf("canteen", "small", "here"), 900),
            DishVariant("big-bowl", setOf("canteen", "large", "here"), 1200),
            DishVariant("regular", setOf("nearby", "large", "here")),
            DishVariant("delivery", setOf("nearby", "large", "away"), 1700),
        ))
    private val rice = MenuDish("r", "白米饭", groups = setOf("main"), priceFen = 0)
    private val menu = MealMenu("m", Meal.LUNCH, "公司午餐", listOf(MenuCategory("main", "主食")),
        dishes = listOf(noodles, rice), facets = listOf(shop, size, service))
    private fun columns(data: MealMenu = menu, layout: PickerLayout = PickerLayout()) =
        PickerColumns(data.dishes, data.categories, library.labels, layout, facets = data.tagFacets())

    @Test fun allSearchWordsAndFiltersMustDescribeOneRealRowEvenWhenItIsNotTheDefault() {
        val tabs = columns()
        val canteen = mapOf(shop.id to "canteen")
        assertEquals(canteen, tabs.valid(canteen))
        assertEquals(listOf(noodles), tabs.shelf(group, canteen, "牛肉　主食 咸鲜 小份").shown)
        assertEquals(listOf(noodles), tabs.shelf(group, emptyMap(), "楼下 外卖").shown)
        assertTrue(tabs.shelf(group, emptyMap(), "食堂 外卖").shown.isEmpty())
        assertTrue(tabs.shelf(group, canteen, "外卖").shown.isEmpty())
        assertTrue(tabs.shelf(shop.id, mapOf(service.id to "away"), "食堂").shown.isEmpty())
        assertTrue(tabs.shelf(group, canteen + (service.id to "away")).shown.isEmpty())
        assertEquals(listOf(noodles, rice), tabs.shelf(group, emptyMap(), "主食").shown)
    }

    @Test fun countsIgnoreOnlyTheActiveFilterAndCountEachDishOncePerChoice() {
        val tabs = columns()
        val canteen = mapOf(shop.id to "canteen")
        val all = tabs.shelf(shop.id, canteen)
        assertEquals(listOf(noodles), all.shown)
        assertEquals(2, all.count(null))
        assertEquals(1, all.count("canteen"))
        assertEquals(1, all.count("nearby"))
        assertEquals(1, all.count(UNTAGGED))
        val away = tabs.shelf(shop.id, canteen + (size.id to "large"), "外卖")
        assertTrue(away.shown.isEmpty())
        assertEquals(1, away.count(null))
        assertEquals(0, away.count("canteen"))
        assertEquals(1, away.count("nearby"))
        assertEquals(0, away.count(UNTAGGED))
        assertEquals(0, tabs.shelf(service.id, canteen).count("away"))
        assertEquals(1, tabs.shelf(group, canteen).count("main"))
    }

    @Test fun emptyCategoriesAndTagsBelongOnlyToRowsThatActuallyLackThem() {
        val drink = MenuDish("d", "豆浆", variants = listOf(
            DishVariant("a", setOf("main", "shiyun:tag/sweet")),
            DishVariant("b", setOf("small")),
        ))
        val tabs = columns(menu.copy(dishes = listOf(drink)))
        val flavor = PickerAxis.FLAVOR.id
        assertEquals(listOf(drink), tabs.shelf(group, emptyMap(), "主食 香甜").shown)
        assertEquals(0, tabs.shelf(group, emptyMap(), "香甜").count(UNGROUPED))
        assertEquals(0, tabs.shelf(flavor, mapOf(group to "main")).count(UNTAGGED))
        assertEquals(1, tabs.shelf(group, mapOf(flavor to UNTAGGED)).count(UNGROUPED))
        assertTrue(tabs.shelf(group, mapOf(group to UNGROUPED), "香甜").shown.isEmpty())
        assertEquals(listOf(drink), tabs.shelf(group, mapOf(group to UNGROUPED), "小份").shown)
    }

    @Test fun hiddenColumnsStaySearchableButDisabledTagsAndOldNamesDoNot() {
        val renamed = shop.copy(tags = shop.tags + ("canteen" to "员工餐厅"))
        val tabs = columns(menu.copy(facets = listOf(renamed, size, service.copy(enabled = false))),
            PickerLayout(hidden = setOf(shop.id)))
        assertFalse(shop.id in tabs.visible)
        assertFalse(service.id in tabs.all)
        assertTrue(tabs.valid(mapOf(shop.id to "canteen", service.id to "away")).isEmpty())
        assertEquals(listOf(noodles), tabs.shelf(group, emptyMap(), "员工餐厅 小份").shown)
        assertTrue(tabs.shelf(group, emptyMap(), "食堂").shown.isEmpty())
        assertTrue(tabs.shelf(group, emptyMap(), "外卖").shown.isEmpty())
        assertTrue(tabs.shelf(group, emptyMap(), "canteen").shown.isEmpty())
        val caption = library.pickerCaption(noodles, false, tabs, tabs.active(group), mapOf(size.id to "small"))
        assertTrue(caption, "员工餐厅" in caption && "堂食" !in caption)
    }

    @Test fun captionsShowTheMatchingRowPriceRatherThanMixingLabelsOrAdvertisingTheDefault() {
        val tabs = columns()
        fun caption(dish: MenuDish, filters: Map<String, String>) =
            library.pickerCaption(dish, false, tabs, tabs.active(group), filters)
        val small = caption(noodles, mapOf(size.id to "small"))
        assertTrue(small, "食堂" in small && "小份" in small && "¥9" in small)
        assertFalse(small, "楼下" in small || "大份" in small || "¥15" in small)
        val regular = caption(noodles, mapOf(shop.id to "nearby", service.id to "here"))
        assertTrue(regular, "楼下" in regular && "¥15" in regular)
        val free = caption(rice, emptyMap())
        assertTrue(free, "¥0" in free || "免费" in free)
    }

    @Test fun keywordPreviewUsesTheMatchingAppearanceButKeepsTheOriginalDishForPicking() {
        val foodId = "house:food/takeout"
        val dish = noodles.copy(photo = "bowl.jpg", variants = noodles.variants.map {
            if (it.id == "delivery") it.copy(appearance = VariantAppearance(foodId), priceFen = 0) else it
        })
        val tabs = columns(menu.copy(dishes = listOf(dish)))
        assertSame(dish, tabs.shelf(group, emptyMap(), "外卖").shown.single())
        assertTrue(tabs.shelf(group, emptyMap(), foodId).shown.isEmpty())
        val preview = requireNotNull(tabs.preview(dish, emptyMap(), "外卖"))
        assertEquals(foodId, preview.face.foodId)
        assertNull(preview.face.photo)
        val caption = library.pickerCaption(dish, true, tabs, tabs.active(group), emptyMap(), preview)
        assertTrue(caption, "外卖" in caption && "¥0" in caption && foodId in caption)
        assertFalse(caption, "堂食" in caption || "默认" in caption)
        val normal = requireNotNull(tabs.preview(dish, emptyMap()))
        assertEquals("regular", normal.row.id)
        assertEquals("bowl.jpg", normal.face.photo)
        assertEquals(4, normal.count)
    }
}
