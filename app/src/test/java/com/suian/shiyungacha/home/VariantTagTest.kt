package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class VariantTagTest {
    private val temperature = DishFacet("temp", "温度", mapOf("cold" to "冰", "hot" to "热", "warm" to "温"))
    private val sizes = DishFacet("size", "份量", mapOf("s" to "小杯", "l" to "大杯"))
    private val cold = DishVariant("first", setOf("cold"), priceFen = 0L, appearance = VariantAppearance())
    private val hot = DishVariant("second", setOf("hot"))
    private val soy = MenuDish("soy", "豆浆", priceFen = 300L, variants = listOf(cold, hot), defaultVariantId = hot.id)

    private fun book(dish: MenuDish, single: Boolean = false): FamilyLobby {
        val groups = defaultGroups + temperature.copy(single = single) + sizes
        val menu = MealMenu("am", Meal.BREAKFAST, "早市", categoriesFor(Meal.BREAKFAST),
            dishes = listOf(dish), facets = groups, explicitFacets = true)
        return FamilyLobby(listOf(menu), tagLibrary = groups)
    }

    @Test fun variantOnlyUsageFollowsRenamesWithoutChangingTheDishOrCollapsingRowsAcrossOneGroup() {
        val renamed = TagCatalog(book(soy)).rename("temp", "cold", "冰镇")!!
        val catalog = TagCatalog(TagCatalog(renamed).rename("temp", null, "冷热")!!)
        val group = catalog.groups.single { it.name == "冷热" }
        assertEquals(setOf("冰镇", "热"), catalog.dishes.single().labels(group))
        assertEquals(listOf("规格 1 · 冰镇"), catalog.dishes.single().variantLabels(group, "cold"))
        assertTrue(catalog.conflicts(group).isEmpty())
        assertEquals(soy, catalog.selection("temp", single = true)!!.active!!.dishes.single())
    }

    @Test fun deletingTheLastTagOrCollapsingTwoRowsRejectsTheWholeChangeEvenInAPausedCopy() {
        val plain = MenuDish("plain", "白粥", tagIds = setOf("cold"))
        val saved = book(plain)
        val pending = saved.begin().writeDish(soy.copy(id = "")).copyDish(plain)
        val catalog = TagCatalog(saved.edit(pending))
        assertNull(catalog.remove("temp", "cold"))
        assertNull(catalog.remove("temp"))
        assertNull(catalog.remove("temp", "cold", "hot"))
        assertNull(catalog.remove("temp", "cold", "hot", keep = true))
        assertEquals(plain, catalog.book.active!!.dishes.single())
        assertEquals(soy.variants, catalog.book.latestDraft!!.clearInput().inputDish().variants)
    }

    @Test fun safeRewritesCoverSavedDraftLoosePendingAndOpenRowsWithoutTouchingPricesAppearanceOrStar() {
        val original = soy.copy(variants = listOf(cold.copy(tagIds = setOf("cold", "s")), hot))
        val loose = original.copy(id = "tea", name = "奶茶")
        val saved = book(original)
        val draft = saved.begin().toggleDish(loose).toggleDish(loose)
            .writeDish(original.copy(id = "")).writeDish(original.copy(name = "豆浆改名中"))
        val initial = saved.edit(draft)
        val merged = TagCatalog(initial).remove("temp", "cold", "warm")!!
        val smaller = TagCatalog(merged).remove("size")!!
        val reopened = MenuCodec.decode(MenuCodec.encode(smaller))
        val editing = reopened.latestDraft!!
        assertEquals("豆浆改名中", editing.writing)
        for (dish in listOf(reopened.active!!.dishes.single(), editing.menu.dishes.single(),
            editing.looseDishes().single(), editing.inputDish(), editing.clearInput().inputDish())) {
            assertEquals(listOf(cold.copy(tagIds = setOf("warm")), hot), dish.variants)
            assertEquals(hot.id, dish.defaultVariantId)
            assertEquals(300L, dish.priceFen)
            assertTrue(dish.tagIds.isEmpty())
        }
        assertEquals(original, initial.active!!.dishes.single())
    }

    @Test fun deletingATagCanKeepDistinctRowsButCannotMakeTheirTagSetsEqual() {
        val first = cold.copy(tagIds = setOf("cold", "s"))
        val different = soy.copy(variants = listOf(first, hot))
        assertEquals(soy.variants, TagCatalog(book(different)).remove("size", "s")!!.active!!.dishes.single().variants)
        val same = soy.copy(variants = listOf(first, hot.copy(tagIds = setOf("cold"))))
        assertNull(TagCatalog(book(same)).remove("size", "s"))
        assertNull(TagCatalog(book(same)).remove("size"))
    }

    @Test fun anUnfinishedRowDoesNotHideNewConflictsOrPreventSafeChanges() {
        val saved = book(MenuDish("rice", "白粥"))
        val pending = soy.copy(id = "", variants = listOf(DishVariant("blank", emptySet()), cold, hot))
        val catalog = TagCatalog(saved.edit(saved.begin().writeDish(pending)))
        val preview = catalog.previewRemoval("temp", "cold", "hot", keep = false)!!
        assertNull(preview.book)
        val warning = preview.problem.orEmpty()
        for (text in listOf("早市", "编辑中", "豆浆", "第 2 行", "第 3 行")) assertTrue(warning, text in warning)
        val updated = catalog.remove("temp", "cold", "warm")!!.latestDraft!!.inputDish()
        assertEquals(listOf(emptySet(), setOf("warm"), setOf("hot")), updated.variants.map { it.tagIds })
    }

    @Test fun categoryPresetRespectsRenamedVariantTagsAndDoesNotCreateAConflictingCategory() {
        val drink = soy.copy(variants = listOf(cold.copy(tagIds = setOf("cold", "饮品")), hot))
        val category = PickerAxis.GROUP.id
        val renamed = TagCatalog(book(drink)).rename(category, "饮品", "喝的")!!
        val menu = TagCatalog(renamed).selection(category, single = true)!!.active!!
        fun apply(value: String) = menu.applyPresetFields(drink, mapOf(category to setOf(value)), setOf(category))
        assertEquals(setOf("饮品"), apply("饮品").second.groups)
        assertEquals(menu to drink, apply("豆饮"))
    }

    @Test fun replacingAVariantOnlyCategoryAddsTheTargetToItsMenuButNotToPublicTags() {
        val drink = soy.copy(variants = listOf(cold.copy(tagIds = setOf("cold", "饮品")), hot))
        val category = PickerAxis.GROUP.id
        val changed = TagCatalog(book(drink)).remove(category, "饮品", "汤羹", keep = true)!!.active!!
        assertTrue(changed.categories.any { it.id == "汤羹" })
        assertTrue(changed.categories.any { it.id == "饮品" })
        assertTrue(changed.dishes.single().groups.isEmpty())
        assertEquals(setOf("cold", "汤羹"), changed.dishes.single().variants.first().tagIds)
    }

    @Test fun singleChoiceNeverResolvesAwayVariantRowsOrConflictsWithPublicTags() {
        val both = soy.copy(variants = listOf(cold.copy(tagIds = setOf("cold", "warm")), hot))
        for (dish in listOf(both, soy.copy(tagIds = setOf("warm")))) {
            val catalog = TagCatalog(book(dish))
            assertEquals(listOf("豆浆"), catalog.conflicts(temperature).map { it.name })
            assertNull(catalog.selection("temp", single = true, resolve = true))
        }
    }

    @Test fun batchAndInlinePublicTagsRespectEachDraftVariantWithoutEditingTheRows() {
        val plain = soy.copy(variants = emptyList(), defaultVariantId = null)
        val saved = book(plain, single = true)
        val draft = saved.begin().writeDish(soy)
        val catalog = TagCatalog(saved.edit(draft))
        val selected = setOf("am" to "soy")
        assertNull(catalog.batch("temp", "warm", selected, add = true))
        assertEquals(draft, draft.toggleDishTag("temp", "warm"))
        assertNull(draft.addDishTag("temp", "常温"))
        val safe = catalog.batch("size", "l", selected, add = true)!!
        assertEquals(setOf("l"), safe.active!!.dishes.single().tagIds)
        assertEquals(soy.variants, safe.latestDraft!!.inputDish().variants)
        assertEquals(setOf("l"), safe.latestDraft!!.inputDish().tagIds)
    }
}
