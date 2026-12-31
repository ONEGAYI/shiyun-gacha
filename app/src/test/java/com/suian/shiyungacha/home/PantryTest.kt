package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class PantryTest {
    @get:Rule val temp = TemporaryFolder()
    private val groups = listOf("主食", "点心", "饮品", "未分类").map { MenuCategory(it, it) }
    private val morning = MealMenu("a", Meal.BREAKFAST, "上班", groups)
    private val catalog = listOf(Food("shaomai", "糯米烧卖"), Food("soy_milk", "豆浆"))
    private val library by lazy { PackLibrary(listOf(temp.baseDefinitions(catalog))) }
    private val model by lazy { morning.stock(library = library).single { it.id == "shaomai" } }

    @Test fun unfinishedNameAndPhotoSurviveEditingAnotherDishAndCategoryDeletion() {
        val hand = MenuDish("", "写到一半", groups = setOf("饮品", "点心"), photo = "a.jpg")
        val first = EditBasket(morning, Combination()).toggleDish(model).writeDish(hand)
        val editing = first.writeDish(model.copy(groups = setOf("主食")))
        assertEquals(first, editing.clearInput())
        val cleaned = editing.removeCategory("饮品", emptyMap())!!
        val next = cleaned.acceptDish()!!
        assertEquals(hand.copy(groups = setOf("点心")), next.inputDish())
        assertEquals(setOf("主食"), next.menu.dishes.single().groups)
        assertNull(next.editingId)
    }

    @Test fun namesAreLocalToTheirMenuAndRenamingDoesNotRewireAnIdentity() {
        val another = morning.copy(id = "b", name = "周末")
        assertNull(morning.renameMenu("  ", listOf(another)))
        assertNull(morning.renameMenu(" 周末 ", listOf(another)))
        assertEquals("周末", morning.renameMenu(" 周末 ", listOf(another.copy(meal = Meal.DINNER)))!!.name)
        assertEquals(morning, morning.renameMenu("上班", listOf(morning, morning.copy(id = "old"))))
        assertNull(morning.category(null, " 主食 "))
        assertNull(morning.category("主食", "  "))
        assertNull(morning.category(UNGROUPED, "汤"))
        val edited = morning.category("点心", "小吃")!!.category(null, "点心")!!
        assertEquals("小吃", edited.categories.single { it.id == "点心" }.name)
        val newId = edited.categories.single { it.name == "点心" }.id
        assertNotEquals("点心", newId)
        val global = DishFacet(PickerAxis.GROUP.id, "类别", mapOf("shared" to "汤羹"))
        val added = edited.copy(facets = listOf(global)).category(null, "汤羹")!!
        assertEquals("shared", added.categories.single { it.name == "汤羹" }.id)
        val selected = edited.copy(dishes = listOf(model)).stock(library = library).single { it.id == model.id }
        assertEquals(setOf("主食", "点心"), selected.groups)
        assertEquals(setOf("未分类"), PickerAxis.GROUP.values(MenuDish("noodles", "新菜", foodId = "home:food/noodles")))
        val toggled = PickerAxis.GROUP.toggle(model, newId)
        assertEquals(setOf("主食", "点心", newId), toggled.groups)
        assertTrue(PickerAxis.GROUP.toggle(toggled, UNGROUPED).groups.isEmpty())
    }

    @Test fun deleteIsAtomicForEveryPresetAndThisMealAndNeverDropsADish() {
        val tea = MenuDish("tea", "大麦茶", groups = setOf("饮品"))
        val soy = morning.stock(library = library).single { it.id == "soy_milk" }
        val menu = morning.copy(
            dishes = listOf(tea, model, soy.copy(groups = setOf("主食", "饮品"))),
            presets = listOf(
                Combination("赶车", mapOf("饮品" to 1)),
                Combination("周末", mapOf("饮品" to 2, "点心" to 1)),
                Combination("解馋", mapOf("点心" to 2))
            ), selected = "赶车"
        )
        val draft = EditBasket(menu, Combination("赶车", mapOf("饮品" to 3)), allowRepeat = true)
        assertEquals(listOf(-1, 0, 1), draft.references("饮品").keys.toList())
        assertNull(draft.removeCategory("饮品", mapOf(0 to null, 1 to "点心")))
        assertNull(draft.removeCategory("饮品", mapOf(-1 to "饮品", 0 to null, 1 to "点心")))
        assertNull(draft.removeCategory("未分类", emptyMap()))
        val choices = mapOf(-1 to "主食", 0 to null, 1 to "点心")
        val result = draft.removeCategory("饮品", choices)!!
        assertFalse(result.allowRepeat)
        assertEquals(listOf("主食", "点心", "未分类"), result.menu.categories.map { it.id })
        assertNull(result.menu.selected)
        assertEquals(listOf("周末", "解馋"), result.menu.presets.map { it.name })
        assertEquals(mapOf("点心" to 3), result.menu.presets.first().counts)
        assertEquals(Combination(counts = mapOf("主食" to 3)), result.plan)
        assertEquals(listOf("tea", "shaomai", "soy_milk"), result.menu.dishes.map { it.id })
        assertEquals(setOf("未分类"), PickerAxis.GROUP.values(result.menu.dishes.first()))
        assertEquals(setOf("主食"), result.menu.dishes.last().groups)
        assertEquals(Combination(), draft.removeCategory("饮品", choices + (-1 to null))!!.plan)
        assertEquals("赶车", draft.menu.selected)
        assertTrue(draft.menu.categories.any { it.id == "饮品" })
    }

    @Test fun consecutiveHandwrittenNamesMustBeUniqueAndNeverMergeWithAModel() {
        val selected = EditBasket(morning, Combination(), allowRepeat = true).toggleDish(model)
        assertFalse(selected.allowRepeat)
        val input = selected.inputDish().copy(name = "  糯米烧卖  ", photo = "a.jpg")
        assertTrue(input.groups.isEmpty())
        val drafted = selected.writeDish(PickerAxis.GROUP.toggle(input, "点心"))
        assertEquals(listOf(model), drafted.menu.dishes)
        assertEquals("  糯米烧卖  ", drafted.writing)
        assertEquals("a.jpg", drafted.inputDish().photo)
        assertEquals(setOf("点心"), drafted.inputDish().groups)
        assertEquals(selected, drafted.clearInput())
        assertNull(drafted.copy(writing = "  ‍ ").acceptDish())
        assertNull(drafted.acceptDish())
        val first = drafted.copy(writing = "  外婆的烧卖  ").acceptDish()!!
        assertNull(first.inputDish().photo)
        assertEquals("", first.writing)
        assertNull(first.copy(writing = "外婆的烧卖").acceptDish())
        val second = first.copy(writing = "鲜肉烧卖").acceptDish()!!
        assertEquals(3, second.menu.dishes.map { it.id }.distinct().size)
        assertEquals(listOf("糯米烧卖", "外婆的烧卖", "鲜肉烧卖"), second.menu.dishes.map { it.name })
        val hand = second.menu.dishes[1]
        assertEquals("a.jpg", hand.photo)
        assertNull(hand.model)
        val unpicked = second.toggleDish(hand)
        assertEquals(2, unpicked.menu.dishes.size)
        assertEquals(hand, unpicked.menu.stock(unpicked.looseDishes(), library).single { it.id == hand.id })
        val restored = unpicked.toggleDish(hand)
        assertNull(restored.writeDish(hand.copy(name = "糯米烧卖")).acceptDish())
        assertEquals(restored.menu, restored.writeDish(hand).acceptDish()!!.menu)
        val changed = restored.writeDish(hand.copy(name = "🍴 / 糯米", photo = null)).acceptDish()!!
        assertEquals(hand.id, changed.menu.dishes.last().id)
        assertNull(changed.menu.dishes.last().photo)
        assertEquals("🍴 / 糯米", changed.menu.dishes.last().name)
        assertEquals(model, changed.menu.dishes.first())
        assertEquals(4, changed.menu.stock(library = library).size)
    }
}
