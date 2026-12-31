package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class TagDefaultsTest {
    private val packs = PackLibrary()
    private val seeded = FamilyLobby().registerDefinitions(packs)
    private val breakfast = seeded.begin().menu
    private val stored = seeded.save(breakfast.copy(dishes = listOf(MenuDish("d", "豆花"))))
    private fun restart(book: FamilyLobby) = MenuCodec.decode(MenuCodec.encode(book)).registerDefinitions(packs)
    private fun erase(book: FamilyLobby, id: String) = requireNotNull(TagCatalog(book).remove(id))

    @Test fun firstRegistrationMakesCustomAndDraftOnlyCategoriesManageable() {
        val group = PickerAxis.GROUP.id
        val original = MealMenu("a", Meal.BREAKFAST, "家里", listOf(MenuCategory("own", "自选")))
        val draft = original.copy(categories = original.categories + MenuCategory("new", "甜汤"))
        val book = restart(FamilyLobby(menus = listOf(original)).edit(EditBasket(draft, Combination())))
        val tags = book.tagLibrary.single { it.id == group }.tags
        assertEquals("自选", tags["own"])
        assertEquals("甜汤", tags["new"])
        assertEquals("自选", book.active!!.categories.single().name)
        val changed = TagCatalog(book).rename(group, "own", "常点")!!
        assertEquals("常点", changed.begin().menu.categories.first().name)
    }

    @Test fun noDeletedGroupReappearsOnReloadQuickPickOrAnotherMenu() {
        val category = PickerAxis.GROUP.id
        val reduced = restart(erase(stored, category))
        val menu = reduced.active!!
        assertTrue(menu.tagFacets().none { it.id == category })
        assertTrue(menu.presetBlock(category, setOf("主食")) != null)
        assertTrue(reduced.begin(newMenu = true).menu.tagFacets().none { it.id == category })
        assertTrue(reduced.begin(newMenu = true).menu.categories.none { it.id != UNGROUPED })
        assertTrue(menu.supports(Combination()))
        assertFalse(menu.supports(Combination("失效", mapOf("主食" to 1))))
    }

    @Test fun resetRebuildsOnlyMissingDefinitionsNotPersonalChoicesOrMemberships() {
        val custom = TagCatalog(stored).createGroup("店铺")!!
        val sweet = TagCatalog(custom).rename(PickerAxis.FLAVOR.id, "shiyun:tag/sweet", "甜甜的")!!
        val noLight = TagCatalog(sweet).remove(PickerAxis.FLAVOR.id, "shiyun:tag/light")!!
        val deleted = erase(erase(noLight, PickerAxis.GROUP.id), PickerAxis.METHOD.id)
        val beforeReset = deleted.edit(deleted.begin().typeDishName("汤圆"))
        val book = restart(beforeReset.restoreTagDefaults())
        val names = book.tagLibrary.associateBy { it.id }
        assertEquals(5, names.size)
        assertTrue(names.values.any { it.name == "店铺" })
        assertEquals("甜甜的", names.getValue(PickerAxis.FLAVOR.id).tags["shiyun:tag/sweet"])
        assertEquals("清淡", names.getValue(PickerAxis.FLAVOR.id).tags["shiyun:tag/light"])
        assertEquals(categoriesFor(Meal.BREAKFAST), book.active!!.categories)
        assertEquals(categoriesFor(Meal.BREAKFAST), book.begin().menu.categories)
        assertEquals("汤圆", book.begin().writing)
        assertEquals(deleted.active!!.dishes, book.active!!.dishes)
        assertEquals(book, book.restoreTagDefaults())
    }

    @Test fun recreatedSameNameCannotBeOverwrittenByReset() {
        val custom = TagCatalog(erase(stored, PickerAxis.FLAVOR.id)).createGroup("口味")!!
        val restored = custom.restoreTagDefaults()
        val customId = custom.tagLibrary.single { it.name == "口味" }.id
        assertEquals("口味", restored.tagLibrary.single { it.id == customId }.name)
        assertNotEquals("口味", restored.tagLibrary.single { it.id == PickerAxis.FLAVOR.id }.name)
        assertEquals(restored, restored.restoreTagDefaults())
    }

    @Test fun anExplicitlyEmptyLibraryIsNotAnUninitializedOne() {
        val book = restart(stored.copy(tagLibrary = emptyList(),
            menus = listOf(stored.active!!.copy(categories = emptyList()).withLibrary(emptyList()))))
        val menu = book.active!!
        assertTrue(menu.editorGroups().isEmpty())
        assertTrue(book.begin(newMenu = true).menu.tagFacets().isEmpty())
        val columns = PickerColumns(menu.dishes, menu.categories, packs.labels, facets = emptyList())
        assertTrue(columns.visible.isEmpty())
        assertEquals(menu.dishes, columns.shelf("", emptyMap(), "豆花").shown)
        val newGroup = book.begin().addDishGroup("午市")!!
        assertEquals(listOf("午市"), MealPath(book).edit().change(newGroup).lobby.tagLibrary.map { it.name })
    }

    @Test fun quickPresetsRespectRemovedAndRenamedDefaultCategories() {
        val id = PickerAxis.GROUP.id
        val drink = mapOf(id to setOf("饮品"))
        val soy = MenuDish("soy", "豆浆")
        val reduced = TagCatalog(stored).remove(id, "饮品")!!
        val (after, item) = reduced.active!!.applyPresetFields(soy, drink, setOf(id))
        assertTrue(after.categories.none { it.name == "饮品" })
        assertTrue(item.groups.isEmpty())
        val renamed = TagCatalog(stored).rename(id, "饮品", "喝的")!!
        val (menu, tagged) = renamed.active!!.applyPresetFields(soy, drink, setOf(id))
        assertTrue(menu.categories.none { it.name == "饮品" })
        assertEquals(setOf("饮品"), tagged.groups)
        assertEquals("喝的", menu.categories.single { it.id in tagged.groups }.name)
    }

    @Test fun deletingAllFourDoesNotPreventCreatingDishesOrSharing() {
        val empty = restart(PickerAxis.entries.fold(stored) { b, axis -> erase(b, axis.id) })
        val dish = empty.begin().typeDishName("拌面").acceptDish()!!
        val saved = restart(empty.save(dish.menu))
        assertEquals(listOf("豆花", "拌面"), saved.active!!.dishes.map { it.name })
        assertTrue(saved.active!!.tagFacets().isEmpty())
        val received = MealPath(saved).importCopy(saved.active!!.forSharing().copy(id = "new", name = "新菜单"))!!
        assertTrue(received.lobby.tagLibrary.isEmpty())
        assertTrue(received.menu!!.tagFacets().isEmpty())
    }
}
