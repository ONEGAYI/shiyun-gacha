package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class CatalogTest {
    private val categories = listOf("主食", "点心", "粥汤", "蛋品", "饮品", "未分类")
        .map { MenuCategory(it, if (it == "点心") "茶点" else it) }
    private val menu = MealMenu("a", Meal.BREAKFAST, "周末", categories)

    @Test fun menuProofHasTwentyUnselectedModelsAndIntersectionCountsIgnoreOnlyCurrentAxis() {
        val catalog = listOf(
            Food("buns", "鲜肉包"), Food("congee", "皮蛋瘦肉粥"), Food("corn_yam", "玉米红薯"),
            Food("custard", "水蒸蛋"), Food("har_gow", "水晶虾饺"), Food("hot_noodles", "热干面"),
            Food("huajuan", "葱香花卷"), Food("hulatang", "胡辣汤"), Food("jianbing", "煎饼果子"),
            Food("lava_bun", "奶黄流沙包"), Food("rice_roll", "粢饭团"), Food("roujiamo", "肉夹馍"),
            Food("sandwich", "鸡蛋三明治"), Food("scallion_pie", "葱油饼"), Food("shaomai", "糯米烧卖"),
            Food("soy_cruller", "豆浆油条"), Food("soy_milk", "豆浆"), Food("tea_egg", "茶叶蛋"),
            Food("wontons", "鲜肉小馄饨"), Food("yogurt", "鲜果燕麦酸奶杯"),
        )
        val items = menu.stock(catalog)
        assertEquals(20, items.size)
        assertTrue(items.all { it.model == it.id && it.flavors.isNotEmpty() &&
            it.methods.isNotEmpty() && it.ingredients.isNotEmpty() && it.groups.isNotEmpty() })
        assertEquals(listOf("糯米烧卖", "水晶虾饺", "豆浆"), items.take(3).map { it.name })
        assertTrue(menu.dishes.isEmpty())
        val filters = mapOf(PickerAxis.GROUP to "点心", PickerAxis.FLAVOR to "咸鲜",
            PickerAxis.METHOD to "蒸制", PickerAxis.INGREDIENT to "米谷")
        val shelf = PickerShelf(items, PickerAxis.INGREDIENT, filters)
        assertEquals(listOf("shaomai"), shelf.shown.map { it.id })
        assertEquals(4, shelf.count(null))
        assertEquals(1, shelf.count("水产"))
        assertEquals(3, shelf.count("面粉"))
        assertEquals(0, shelf.count("蛋奶"))
        assertEquals("茶点", PickerAxis.GROUP.options(categories).getValue("点心"))
        assertEquals(listOf("shaomai", "rice_roll"),
            PickerShelf(items, PickerAxis.GROUP, filters - PickerAxis.GROUP).shown.map { it.id })
    }
}
