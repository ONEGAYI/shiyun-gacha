package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class DishEditorTest {
    @get:Rule val temp = TemporaryFolder()
    private val soy = "shiyun:food/soy_milk"
    private val dumpling = "shiyun:food/shaomai"
    private val flavor = PickerAxis.FLAVOR.id
    private val library by lazy { PackLibrary(listOf(temp.baseDefinitions())) }
    private val batch = EditBasket(MealMenu("a", Meal.BREAKFAST, "上班", categoriesFor(Meal.BREAKFAST),
        facets = listOf(DishFacet("mine", "场合", mapOf("brunch" to "周末")))), Combination())
    private val custom = MenuDish("a1", "咸豆浆", groups = setOf("主食"), flavors = setOf("咸鲜"),
        photo = "soy.jpg", tagIds = setOf("brunch"), adoption = DishAdoption())

    private fun reopen(draft: EditBasket): EditBasket =
        MenuCodec.decode(MenuCodec.encode(FamilyLobby().edit(draft))).latestDraft!!

    @Test fun quickAddAssignsAnIdentityOnlyOnceAndConflictsCanBeRenamed() {
        val candidate = batch.menu.stock(library = library).single { it.foodId == soy }
        val first = batch.pickDish(candidate, library)!!
        val picked = first.menu.dishes.single()
        assertNotEquals(candidate.id, picked.id)
        assertEquals(soy, picked.adoption?.source)
        assertNull(first.pickDish(candidate, library))
        assertEquals(first, first.toggleDish(candidate))
        val loose = first.pickDish(picked, library)!!
        val withOther = loose.toggleDish(custom.copy(name = "豆浆"))
        val saved = reopen(withOther).looseDishes().single()
        assertNull(withOther.pickDish(saved, library))
        val restored = withOther.pickDish(saved, library, " 热豆浆 ")!!
        assertTrue(restored.looseDishes().isEmpty())
        assertEquals(listOf("豆浆", "热豆浆"), restored.menu.dishes.map { it.name })
        assertEquals(picked.id, restored.menu.dishes.last().id)
        assertTrue("name" in restored.menu.dishes.last().adoption!!.personal)
    }

    @Test fun onlyTheFirstPickAddsMissingCategoriesAndReusesSharedIds() {
        val group = DishFacet(PickerAxis.GROUP.id, "类别", mapOf("shared" to "饮品"))
        val draft = batch.copy(menu = batch.menu.copy(
            categories = batch.menu.categories.filterNot { it.name == "饮品" }, facets = listOf(group)))
        val candidate = draft.menu.stock(library = library).single { it.foodId == soy }
        assertTrue(candidate.groups.isEmpty())
        val picked = draft.pickDish(candidate, library)!!
        val row = picked.menu.dishes.single()
        assertEquals(setOf("shared"), row.groups)
        assertEquals("饮品", picked.menu.categories.single { it.id == "shared" }.name)
        val edited = picked.writeDish(row.copy(groups = emptySet())).acceptDish(library)!!
        val off = edited.pickDish(edited.menu.dishes.single(), library)!!
        assertTrue(off.pickDish(off.looseDishes().single(), library)!!.menu.dishes.single().groups.isEmpty())
    }

    @Test fun activeClearsAndPersonalTagsSurviveAnotherAppearanceAndRestart() {
        val first = batch.useAppearance(soy, library)
        val filled = first.inputDish()
        assertEquals("豆浆", filled.name)
        assertEquals(setOf("饮品"), filled.groups)
        assertEquals(setOf("清淡"), filled.flavors)
        val typed = first.typeDishName("").let { draft ->
            val row = draft.inputDish()
            draft.writeDish(row.copy(flavors = emptySet(), tagIds = setOf("brunch"),
                adoption = row.adoption!!.copy(personal = row.adoption.personal + flavor + "mine")))
        }
        val next = reopen(typed).useAppearance(dumpling, library)
        val changed = next.inputDish()
        assertEquals("", changed.name)
        assertTrue(changed.flavors.isEmpty())
        assertEquals(setOf("brunch"), changed.tagIds)
        assertEquals(setOf("主食", "点心"), changed.groups)
        assertEquals(setOf("蒸制"), changed.methods)
        assertNull(next.acceptDish())
        val saved = next.typeDishName("家里的烧卖").acceptDish(library)!!.menu.dishes.single()
        assertEquals(dumpling, saved.adoption!!.source)
        assertEquals(library.presetValues(dumpling), saved.adoption.baseline)
        assertTrue(saved.adoption.personal.containsAll(setOf("name", flavor, "mine")))
    }

    @Test fun borrowingALookIsNotAdoptionAndChangingMediaDropsOnlyOldReferences() {
        val own = batch.typeDishName("紫米浆").useAppearance(soy, library, fill = false)
        val saved = own.acceptDish(library)!!.menu.dishes.single()
        assertEquals("紫米浆", saved.name)
        assertTrue(saved.groups.isEmpty())
        assertEquals(DishAdoption(), saved.adoption)
        assertNotNull(saved.reference?.source)
        val before = saved.copy(model = "soy_milk")
        val edit = batch.toggleDish(before).writeDish(before)
        val photo = edit.useCard(library, photo = "new.jpg").acceptDish(library)!!
        val row = photo.menu.dishes.single()
        assertEquals(saved.id, row.id)
        assertEquals("new.jpg", row.photo)
        assertNull(row.model)
        assertNull(row.foodId)
        assertNull(row.reference)
        assertNull(row.packName)
        assertNull(row.packCategories)
        assertEquals(DishAdoption(), row.adoption)
        val nameCard = photo.writeDish(row).useCard(library).inputDish()
        assertNull(nameCard.photo)
        assertTrue(nameCard.isHandwritten)
        val next = photo.writeDish(row).useAppearance(dumpling, library).inputDish()
        assertNull(next.photo)
        assertEquals("紫米浆", next.name)
        assertEquals(dumpling, next.foodId)
        assertEquals(DishAdoption(), next.adoption)
    }

    @Test fun renamingABorrowedLookDoesNotAddLegacyTrackingOrPackUpdates() {
        val own = batch.typeDishName("玉米浆").useAppearance(soy, library, fill = false).acceptDish(library)!!
        val edit = own.writeDish(own.menu.dishes.single()).typeDishName("鲜玉米浆")
        val accepted = reopen(edit).followPacks(library).acceptDish(library)!!
        val saved = accepted.menu.dishes.single()
        assertNull(saved.packName)
        assertNull(saved.packCategories)
        assertEquals(DishAdoption(), saved.adoption)
        assertEquals("鲜玉米浆", saved.name)
        assertEquals(soy, saved.foodId)
    }

    @Test fun aCopyIsANewItemAndNeverOverwritesAPendingDishOrItsOriginal() {
        val pending = batch.toggleDish(custom).typeDishName("没写完").useCard(library, "mine.jpg")
        val copy = reopen(pending.copyDish(custom))
        assertNull(copy.editingId)
        assertEquals(custom.copy(id = ""), copy.inputDish())
        assertNull(copy.acceptDish())
        val other = copy.useAppearance(dumpling, library)
        assertEquals(custom.name, other.writing)
        assertEquals(custom.groups, other.inputDish().groups)
        assertNull(other.inputDish().photo)
        assertNull(other.acceptDish())
        val accepted = other.typeDishName("咸豆浆配烧卖").acceptDish(library)!!
        assertEquals(custom, accepted.menu.dishes.first())
        val added = accepted.menu.dishes.last()
        assertNotEquals(custom.id, added.id)
        assertEquals(custom.tagIds, added.tagIds)
        assertEquals(dumpling, added.foodId)
        assertEquals(DishAdoption(), added.adoption)
        assertEquals(pending.inputDish(), accepted.inputDish())
    }

    @Test fun applyingAPresetIsExplicitPerFieldAndIndependentOfTheAppearance() {
        val edit = batch.toggleDish(custom).writeDish(custom).useAppearance(soy, library)
        assertEquals("咸豆浆", edit.writing)
        assertEquals(setOf("主食"), edit.inputDish().groups)
        val applied = edit.applyDishPreset(library, setOf(flavor))
        val changed = applied.inputDish()
        assertEquals("咸豆浆", changed.name)
        assertEquals(setOf("主食"), changed.groups)
        assertEquals(setOf("清淡"), changed.flavors)
        assertTrue(changed.methods.isEmpty())
        assertEquals(setOf("brunch"), changed.tagIds)
        assertEquals(soy, changed.adoption!!.source)
        assertTrue("name" in changed.adoption.personal)
        assertFalse(flavor in changed.adoption.personal)
        val switched = applied.useAppearance(dumpling, library)
        val done = switched.acceptDish(library)!!.menu.dishes.single()
        assertEquals(dumpling, done.foodId)
        assertEquals(soy, done.adoption?.source)
        assertEquals(setOf("清淡"), done.flavors)
        assertEquals(soy, switched.useCard(library).inputDish().adoption?.source)
        val own = batch.toggleDish(custom.copy(name = "豆浆")).typeDishName("我的豆奶")
        val taken = own.useAppearance(soy, library).applyDishPreset(library, setOf("name"))
        assertEquals("我的豆奶", taken.writing)
        val newDish = batch.useAppearance(soy, library, fill = false).applyDishPreset(library, setOf("name"))
        assertEquals("豆浆", reopen(newDish).useAppearance(dumpling, library).writing)
    }

    @Test fun storedDishMappingKeepsTypingAndDoesNotTransformTheSelectedList() {
        val loose = custom.copy(id = "b2", name = "备用")
        val draft = batch.toggleDish(custom).toggleDish(loose).toggleDish(loose)
            .writeDish(custom.copy(id = "", name = "一半"))
            .writeDish(custom).typeDishName("继续输入 ")
        val mapped = reopen(draft).mapStoredDishes { it.copy(tagIds = setOf("changed")) }
        assertEquals(listOf(custom), mapped.menu.dishes)
        assertEquals("继续输入 ", mapped.writing)
        assertEquals(custom.id, mapped.inputDish().id)
        assertEquals("b2", mapped.looseDishes().single().id)
        for (dish in listOf(mapped.inputDish(), mapped.clearInput().inputDish(), mapped.looseDishes().single())) {
            assertEquals(setOf("changed"), dish.tagIds)
            assertEquals("soy.jpg", dish.photo)
        }
        assertEquals("一半", mapped.clearInput().writing)
    }

    @Test fun globalTagRemovalProtectsBothCurrentAndPausedNewDishesOnTheNextSwap() {
        val fresh = batch.toggleDish(custom).useAppearance(soy, library)
        for (paused in listOf(false, true)) {
            val editing = if (paused) fresh.writeDish(custom) else fresh
            val book = FamilyLobby(tagLibrary = editing.menu.tagFacets()).edit(editing)
            val removed = TagCatalog(book).remove(flavor, "shiyun:tag/light")!!
            val restored = reopen(removed.latestDraft!!)
            val active = if (paused) restored.clearInput() else restored
            assertTrue(active.inputDish().flavors.isEmpty())
            val changed = active.useAppearance(dumpling, library).inputDish()
            assertEquals(emptySet<String>(), changed.flavors)
            assertTrue(flavor in changed.adoption!!.personal)
            assertEquals(setOf("蒸制"), changed.methods)
        }
    }

    @Test fun oldUnfinishedAndLooseRowsStillUseTheirOriginalIdsAndGroups() {
        val row = """{"name":"半份","groups":["主食"],"photo":"old.jpg"}"""
        val draft = batch.copy(fields = mapOf("pantry.loose.old" to row, "pantry.unfinished" to row))
        assertEquals(MenuDish("old", "半份", groups = setOf("主食"), photo = "old.jpg"),
            draft.looseDishes().single())
        assertEquals(setOf("主食"), draft.clearInput().inputDish().groups)
    }

    @Test fun legacyUnfinishedHandwritingAndTagsAreNotBlankFieldsOnFirstAppearanceSwap() {
        val row = """{"name":"","groups":["点心"],"flavors":["咸鲜"],"photo":"old.jpg"}"""
        val draft = batch.copy(writing = "老街豆浆", fields = mapOf("pantry.input" to row))
        val edited = reopen(draft).useAppearance(soy, library)
        val dish = edited.inputDish()
        assertEquals("老街豆浆", dish.name)
        assertEquals(setOf("点心"), dish.groups)
        assertEquals(setOf("咸鲜"), dish.flavors)
        assertEquals(setOf("水煮"), dish.methods)
        assertNull(dish.photo)
        assertTrue(dish.adoption!!.personal.containsAll(setOf("name", flavor, PickerAxis.GROUP.id)))
    }

    @Test fun deletingAnOldCategoryCannotBreakNewConditions() {
        val condition = TagRule(none = setOf("主食"))
        val whole = Combination(whole = condition)
        val row = Combination("周末", mapOf("a" to 1), parts = mapOf("a" to condition))
        assertNull(batch.copy(plan = whole).removeCategory("主食", emptyMap()))
        assertNull(batch.copy(menu = batch.menu.copy(presets = listOf(row))).removeCategory("主食", emptyMap()))
    }
}
