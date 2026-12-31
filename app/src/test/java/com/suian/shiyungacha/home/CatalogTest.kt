package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class CatalogTest {
    @get:Rule val temp = TemporaryFolder()
    private val categories = listOf("主食", "点心", "粥汤", "蛋品", "饮品", "未分类")
        .map { MenuCategory(it, if (it == "点心") "茶点" else it) }
    private val menu = MealMenu("a", Meal.BREAKFAST, "周末", categories)

    @Test fun renamedDishesCanShareOneAppearanceWithoutHidingItsQuickPick() {
        val library = PackLibrary(listOf(temp.baseDefinitions(listOf(Food("tea_egg", "茶叶蛋")))))
        val first = MenuDish("tea_egg", "卤蛋", foodId = "shiyun:food/egg", groups = setOf("蛋品"))
        val second = first.copy(id = "p:tea_egg", name = "温泉蛋", groups = setOf("点心"))
        val basket = EditBasket(menu.copy(dishes = listOf(first, second)), Combination())
        val stock = basket.menu.stock(library = library)
        assertEquals(setOf("卤蛋", "温泉蛋", "茶叶蛋"), stock.map { it.name }.toSet())
        val quick = stock.single { it.name == "茶叶蛋" }
        assertEquals("p:p:tea_egg", quick.id)
        assertEquals(first.foodId, quick.foodId)
        val selected = basket.pickDish(quick, library)!!
        val added = selected.menu.dishes.last()
        assertNotEquals(quick.id, added.id)
        assertEquals(listOf(first, second, added), selected.menu.dishes)
        val loose = selected.pickDish(first, library)!!.pickDish(added, library)!!
        val restored = loose.menu.stock(loose.looseDishes(), library)
        assertEquals(3, restored.size)
        assertEquals(setOf(first, second, added), restored.toSet())
        val picked = loose.pickDish(restored.single { it.id == first.id }, library)!!
        assertEquals(listOf(second.id, first.id), picked.menu.dishes.map { it.id })
        assertEquals(listOf(added), picked.looseDishes())
        val again = picked.pickDish(restored.single { it.id == added.id }, library)!!
        assertEquals(added, again.menu.dishes.last())
        assertTrue(again.looseDishes().isEmpty())
    }

    @Test fun singleChoiceDoesNotPickOneOfTwoSuggestedCategoriesJustBecauseTheOtherIsMissing() {
        val library = PackLibrary(listOf(temp.baseDefinitions(listOf(Food("shaomai", "糯米烧卖")))))
        // 当前菜单把「点心」改成了「茶点」，两项建议只有「主食」能直接映射。
        val single = menu.copy(facets = listOf(DishFacet(PickerAxis.GROUP.id, "类别", single = true)))
        val dish = single.stock(library = library).single()
        assertEquals(setOf("主食", "点心"), dish.adoption!!.baseline[PickerAxis.GROUP.id])
        assertTrue(dish.groups.isEmpty())
        val selected = EditBasket(single, Combination()).pickDish(dish, library)!!
        assertTrue(selected.menu.dishes.single().groups.isEmpty())
        assertEquals(single.categories, selected.menu.categories)
    }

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
        val library = PackLibrary(listOf(temp.baseDefinitions(catalog)))
        val items = menu.copy(categories = categoriesFor(Meal.BREAKFAST)).stock(library = library)
        assertEquals(20, items.size)
        assertEquals(catalog.map { it.key }.toSet(), items.map { it.id }.toSet())
        assertTrue(items.all { it.model == null && it.foodId == LegacyFoods.foodId(it.id) && it.flavors.isNotEmpty() &&
            it.methods.isNotEmpty() && it.ingredients.isNotEmpty() && it.groups.isNotEmpty() })
        assertEquals(listOf("糯米烧卖", "水晶虾饺", "豆浆"), items.take(3).map { it.name })
        assertTrue(menu.dishes.isEmpty())
        // 分类改名后，菜单里的已选行仍用原分类 ID；包的建议不能改写它们。
        assertEquals(items, menu.copy(dishes = items).stock(library = library))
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
