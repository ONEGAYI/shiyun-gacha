package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class TagCatalogTest {
    private val shops = DishFacet("shop", "店铺", mapOf("a" to "西街", "b" to "东街"), draw = true)
    private val bun = MenuDish("bun", "生煎包", groups = setOf("主食"), tagIds = setOf("a"))
    private val early = MealMenu("morning", Meal.BREAKFAST, "上班", categoriesFor(Meal.BREAKFAST),
        dishes = listOf(bun)).let { it.copy(facets = it.tagFacets() + shops) }
    private val late = early.copy(id = "late", name = "周末",
        facets = listOf(shops.copy(enabled = false, draw = false)))
    private val book = FamilyLobby(listOf(early, late), tagLibrary = early.tagFacets().map {
        if (it.id == "menu.category") it.copy(tags = it.tags - UNGROUPED) else it
    }).edit(EditBasket(early, Combination()).writeDish(bun.copy(name = "写到一半")))

    @Test fun globalNameAndSortFollowIdsWithoutOverwritingLocalFlagsOrTheDraft() {
        val named = TagCatalog(book).rename("shop", null, " 餐厅 ")!!
        val labels = TagCatalog(named).rename("shop", "b", "新街")!!
        assertNull(TagCatalog(labels).rename("shop", "b", "西街"))
        assertNull(TagCatalog(labels).rename("menu.category", UNGROUPED, "其他"))
        val sorted = TagCatalog(labels).move("shop", "b", -1)!!
        assertNotEquals(labels, sorted)
        val restored = MenuCodec.decode(MenuCodec.encode(sorted))
        val snapshots = restored.menus.map { it.tagFacets() } +
            listOf(restored.drafts.getValue("morning").menu.tagFacets(), restored.tagLibrary)
        for (snapshot in snapshots) {
            val group = snapshot.single { it.id == "shop" }
            assertEquals("餐厅", group.name)
            assertEquals(listOf("b" to "新街", "a" to "西街"), group.tags.toList())
        }
        assertFalse(restored.menus.last().tagFacets().single { it.id == "shop" }.enabled)
        assertTrue(restored.menus.first().tagFacets().single { it.id == "shop" }.draw)
        assertEquals("写到一半", restored.drafts.getValue("morning").inputDish().name)
        assertEquals(listOf(bun), restored.menus.first().dishes)
    }

    @Test fun creationIsGlobalButEachMenuDecidesWhetherToShowAndUseAGroup() {
        val created = TagCatalog(book).createGroup("温度")!!
        val groupId = created.tagLibrary.single { it.name == "温度" }.id
        assertTrue(created.menus.first().tagFacets().single { it.id == groupId }.enabled)
        assertFalse(created.menus.last().tagFacets().single { it.id == groupId }.enabled)
        assertNull(TagCatalog(created).createGroup(" 温度 "))
        val withTag = TagCatalog(created).createTag(groupId, "微热")!!
        val tag = withTag.tagLibrary.single { it.id == groupId }.tags.keys.single()
        assertNull(TagCatalog(withTag).createTag(groupId, " 微热"))
        val enabled = TagCatalog(withTag).configure(groupId, "morning", enabled = true, draw = true)!!
        val hidden = TagCatalog(enabled).configure(groupId, "late", enabled = false, draw = false)!!
        fun MealMenu.temperature() = tagFacets().single { it.id == groupId }
        assertEquals(mapOf(tag to "微热"), hidden.menus.first().temperature().tags)
        assertTrue(hidden.drafts.getValue("morning").menu.temperature().draw)
        assertTrue(hidden.menus.first().temperature().enabled)
        assertFalse(hidden.menus.last().temperature().enabled)
        val reordered = TagCatalog(hidden).move(groupId, null, -1)!!
        assertEquals("shop", reordered.tagLibrary.last().id)
        assertEquals(groupId, reordered.menus.first().tagFacets().dropLast(1).last().id)
        val extra = TagCatalog(reordered).createTag("menu.category", "豆饮")!!
        val newId = extra.tagLibrary.single { it.id == "menu.category" }.tags.entries.single { it.value == "豆饮" }.key
        val renamed = TagCatalog(extra).rename("menu.category", newId, "米饮")!!
        assertTrue(MenuCategory(newId, "米饮") in renamed.menus.first().categories)
        assertFalse(MenuCategory(newId, "米饮") in renamed.menus.last().categories)
        val shared = TagCatalog(renamed).includeCategory(newId, "late")!!
        assertTrue(shared.menus.all { MenuCategory(newId, "米饮") in it.categories })
        assertFalse(UNGROUPED in renamed.tagLibrary.first { it.id == "menu.category" }.tags)
    }

    @Test fun oneMenuChoiceControlsFilterAndDrawIndependentlyOfOtherMenusWithoutErasingTags() {
        var current = book
        for (choice in listOf(TagUse.FIND, TagUse.OFF, TagUse.DRAW)) {
            val updated = TagCatalog(current).configure("shop", "morning", choice.enabled, choice.draw)!!
            current = MenuCodec.decode(MenuCodec.encode(updated))
            val menu = current.menus.first()
            fun MealMenu.usage() = tagFacets().single { it.id == "shop" }.tagUse
            assertEquals(choice, menu.usage())
            assertEquals(choice, current.drafts.getValue("morning").menu.usage())
            assertEquals(TagUse.OFF, current.menus.last().usage())
            assertEquals(setOf("a"), menu.dishes.single().tagIds)
            val columns = PickerColumns(menu.dishes, menu.categories, PackLibrary().labels, facets = menu.tagFacets())
            assertEquals(choice != TagUse.OFF, "shop" in columns.visible)
            val conditions = ConditionChoices(menu)
            assertEquals(choice == TagUse.DRAW, conditions.canUse(TagRule(all = setOf("a")), null))
            assertEquals(1, conditions.eligible(TagRule(), null).size)
        }
    }

    @Test fun cannotDisableAnActiveFieldUntilTheNamedMealAndAdvancedConditionsAreAdjusted() {
        val dinner = early.copy(presets = listOf(Combination("午后", mapOf("份" to 1),
            parts = mapOf("份" to TagRule(any = setOf("a"))))))
        val used = TagCatalog(book.copy(menus = listOf(dinner, late)))
        assertTrue(used.references("shop", "a").single().contains("午后"))
        assertTrue(used.references("shop", "b").isEmpty())
        assertNull(used.configure("shop", "morning", enabled = false, draw = false))
        assertNull(used.configure("shop", "morning", enabled = true, draw = false))
        assertNotNull(used.configure("shop", "late", enabled = false, draw = false))
        val current = book.drafts.getValue("morning").copy(plan = Combination(whole = TagRule(none = setOf("a"))))
        assertNull(TagCatalog(book.edit(current)).configure("shop", "morning", enabled = true, draw = false))
        val panel = Measure("morning", PortionEdit(true, emptyMap(), sameFacet = "shop"), false)
        assertNull(TagCatalog(book, panel).configure("shop", "morning", enabled = false, draw = false))
    }

    @Test fun batchTargetsMenuAndDishIdentityEvenWhenAnotherMenuReusesTheSameLocalId() {
        val catalog = TagCatalog(book)
        val selected = setOf("morning" to "bun")
        val added = catalog.batch("shop", "b", selected, true)!!
        val updated = added.menus.first().dishes.single()
        assertEquals(setOf("a", "b"), updated.tagIds)
        assertEquals(setOf("shop"), updated.adoption!!.personal)
        assertEquals(bun, added.menus.last().dishes.single())
        val editing = added.drafts.getValue("morning")
        assertEquals(updated, editing.menu.dishes.single())
        assertEquals(updated.copy(name = "写到一半"), editing.inputDish())
        val after = TagCatalog(added).batch("shop", "a", selected, false)!!
        assertEquals(setOf("b"), after.drafts.getValue("morning").inputDish().tagIds)
        assertEquals(setOf("a"), after.menus.last().dishes.single().tagIds)
        assertNull(TagCatalog(after).batch("shop", "b", setOf("missing" to "bun"), false))
    }

    @Test fun convertingToSingleRequiresAnExplicitConflictDecisionAndPreservesTheFirstByGroupOrder() {
        val both = bun.copy(tagIds = linkedSetOf("b", "a"))
        val before = book.edit(EditBasket(early, Combination()).writeDish(both.copy(id = "")))
        val catalog = TagCatalog(before)
        assertNull(catalog.selection("shop", single = true))
        val single = catalog.selection("shop", single = true, resolve = true)!!
        assertEquals(setOf("a"), single.drafts.getValue("morning").inputDish().tagIds)
        val next = TagCatalog(single).batch("shop", "b", setOf("morning" to "bun"), true)!!
        assertEquals(setOf("b"), next.menus.first().dishes.single().tagIds)
        assertTrue(next.menus.last().tagFacets().first { it.id == "shop" }.single)
    }

    @Test fun deletingADefinitionNeverDropsOrSilentlyRewritesAPlanReference() {
        val category = "menu.category"
        val simple = early.copy(presets = listOf(Combination("一人份", mapOf("主食" to 1))))
        assertNull(TagCatalog(book.copy(menus = listOf(simple))).remove(category, "主食"))
        val rule = Combination("任选", whole = TagRule(all = setOf("主食")))
        assertNull(TagCatalog(book.edit(EditBasket(early, rule))).remove(category, "主食"))
        val byPart = PortionEdit(false, mapOf("row" to 1), parts = mapOf("row" to TagRule(none = setOf("a"))))
        val tuning = TagCatalog(book.tune(FamilyLobby.editorKey("morning"), byPart))
        assertNull(tuning.remove("shop", "a", "b"))
        assertNull(tuning.remove("shop"))
        val common = book.tune("morning", PortionEdit(true, emptyMap(), sameFacet = "shop"))
        assertNull(TagCatalog(common).remove("shop"))
        val last = TagCatalog(common).remove("shop", "b")!!
        assertNull(TagCatalog(last).remove("shop", "a"))
        val intentional = early.copy(presets = listOf(Combination("自由", mapOf("主食" to 1),
            parts = mapOf("主食" to TagRule()))))
        assertNotNull(TagCatalog(book.copy(menus = listOf(intentional))).remove(category, "主食"))
        assertNull(TagCatalog(book).remove(category, UNGROUPED))
        assertNull(TagCatalog(book.copy(menus = listOf(simple))).remove(category))
        assertNull(TagCatalog(book).remove("shop", "a", "a"))
        assertNull(TagCatalog(book).remove("shop", "a", "主食"))
    }

    @Test fun mergeCoversLooseDishesAnUnfinishedNameAndEditingWithoutPromotingDraftData() {
        val loose = bun.copy(id = "soy", name = "豆浆")
        val draft = EditBasket(early.copy(dishes = listOf(bun, loose)), Combination())
            .toggleDish(loose).writeDish(bun.copy(id = "", name = "另一道"))
            .writeDish(bun.copy(name = "生煎包改名中"))
        val initial = book.edit(draft)
        val replaced = TagCatalog(initial).remove("shop", "a", "b", keep = true)!!
        assertEquals(setOf("a", "b"), replaced.tagLibrary.single { it.id == "shop" }.tags.keys)
        assertTrue(replaced.menus.all { it.dishes.single().tagIds == setOf("b") })
        val merged = TagCatalog(initial).remove("shop", "a", "b")!!
        val after = merged.drafts.getValue("morning")
        assertEquals(mapOf("b" to "东街"), after.menu.tagFacets().single { it.id == "shop" }.tags)
        assertEquals(setOf("b"), after.looseDishes().single().tagIds)
        assertEquals(setOf("b"), after.inputDish().tagIds)
        assertEquals("生煎包改名中", after.writing)
        assertEquals(setOf("b"), after.clearInput().inputDish().tagIds)
        assertEquals("另一道", after.clearInput().writing)
        assertEquals("生煎包", merged.menus.first().dishes.single().name)
        val deleted = TagCatalog(merged).remove("shop")!!
        assertTrue(deleted.tagLibrary.none { it.id == "shop" })
        assertTrue(deleted.drafts.getValue("morning").looseDishes().single().tagIds.isEmpty())
        assertTrue(deleted.menus.all { it.dishes.single().tagIds.isEmpty() })
    }

    @Test fun categoryMergeMovesDishesWithoutStrandingAnyGroupIdOrReusingItAsAnExtraTag() {
        val withCategory = TagCatalog(book).createTag("menu.category", "米面")!!
        val dest = withCategory.menus.first().categories.first { it.name == "米面" }.id
        val merged = TagCatalog(withCategory).remove("menu.category", "主食", dest)!!
        for (menu in merged.menus) {
            assertTrue(menu.categories.none { it.id == "主食" })
            assertTrue(menu.categories.any { it.id == dest })
            val dish = menu.dishes.single()
            assertEquals(setOf(dest), dish.groups)
            assertEquals(setOf("a"), dish.tagIds)
        }
        val cleared = TagCatalog(merged).remove("menu.category", dest)!!
        assertTrue(cleared.menus.all { it.dishes.single().groups.isEmpty() })
    }

    @Test fun singleSelectionChecksEverySuspendedInputBeforeChangingTheWholeLibrary() {
        val pending = EditBasket(early, Combination()).writeDish(
            bun.copy(id = "", name = "第一稿", tagIds = setOf("a", "b")))
            .copyDish(bun.copy(name = "第二稿")).copyDish(bun.copy(name = "第三稿"))
        val catalog = TagCatalog(book.edit(pending))
        assertEquals(listOf("第一稿"), catalog.conflicts(shops).map { it.name })
        assertNull(catalog.selection("shop", true))
        val next = catalog.selection("shop", single = true, resolve = true)!!
        val first = next.drafts.getValue("morning").clearInput().clearInput().inputDish()
        assertEquals("第一稿", first.name)
        assertEquals(setOf("a"), first.tagIds)
    }

    @Test fun perMenuCategorySubsetAndEarlierLocalIdsCannotLeaveAPlanWithoutItsGroup() {
        val category = "menu.category"
        val only = early.copy(categories = early.categories.filter { it.id == "主食" || it.id == UNGROUPED },
            presets = listOf(Combination("同类", sameFacet = category)))
        assertNull(TagCatalog(book.copy(menus = listOf(only))).remove(category, "主食"))
        val older = early.copy(categories = early.categories + MenuCategory("earlier", "饭团"),
            presets = listOf(Combination("旧搭配", mapOf("earlier" to 2))))
        assertNull(TagCatalog(book.copy(menus = listOf(older))).configure(category, older.id, false, false))
    }

    @Test fun replacingOnlyDishLabelsDoesNotAddCategoriesToUnrelatedMenus() {
        val empty = late.copy(dishes = emptyList())
        val added = TagCatalog(book.copy(menus = listOf(early, empty))).createTag("menu.category", "面点")!!
        val target = added.menus.first().categories.single { it.name == "面点" }
        val replaced = TagCatalog(added).remove("menu.category", "主食", target.id, keep = true)!!
        assertEquals(setOf(target.id), replaced.menus.first().dishes.single().groups)
        assertTrue(replaced.menus.first().categories.any { it.id == "主食" })
        assertFalse(target in replaced.menus.last().categories)
    }

    @Test fun mergingABuiltInTagUpdatesLegacyValuesWithoutDiscardingUnknownLabels() {
        val original = early.copy(dishes = listOf(bun.copy(
            flavors = setOf("香甜", "自带旧口味"), methods = setOf("蒸制"))))
        val source = book.copy(menus = listOf(original))
        val changed = TagCatalog(source).remove("shiyun:facet/flavor", "shiyun:tag/sweet", "shiyun:tag/light")!!
        val edited = changed.menus.single().dishes.single()
        assertEquals(setOf("清淡", "自带旧口味"), edited.flavors)
        assertEquals(setOf("蒸制"), edited.methods)
        assertEquals(setOf("a"), edited.tagIds)
        assertEquals(setOf("shiyun:facet/flavor"), edited.adoption!!.personal)
        assertFalse("shiyun:tag/sweet" in changed.tagLibrary.single { it.id == "shiyun:facet/flavor" }.tags)
    }

    @Test fun removingBuiltInsClearsTheirOldValuesAndCustomChoicesEvenInsideUnfinishedDrafts() {
        val added = TagCatalog(book).createTag("shiyun:facet/flavor", "葱香")!!
        val custom = added.tagLibrary.single { it.id == "shiyun:facet/flavor" }.tags.keys.last()
        val dish = bun.copy(groups = setOf("老分类"), flavors = setOf("香甜", "旧口味"),
            methods = setOf("旧做法"), ingredients = setOf("蛋奶"), tagIds = setOf("a", custom))
        val menu = added.menus.first().copy(categories = early.categories + MenuCategory("老分类", "老分类"),
            dishes = listOf(dish))
        val draft = EditBasket(menu, Combination()).toggleDish(dish)
            .writeDish(dish.copy(id = "", name = "第一稿")).copyDish(dish.copy(name = "另一稿"))
        var current = added.copy(menus = listOf(menu)).edit(draft)
        for (id in listOf("menu.category", "shiyun:facet/flavor", "shiyun:facet/method", "shiyun:facet/ingredient")) {
            val removed = TagCatalog(current).remove(id)
            assertNotNull(id, removed)
            current = removed!!
            assertTrue(current.tagLibrary.none { it.id == id })
            assertTrue(current.menus.single().facets.none { it.id == id })
            assertTrue(current.menus.single().tagFacets().none { it.id == id })
            if (id == "menu.category") assertTrue(current.menus.single().categories.isEmpty())
        }
        val edit = current.drafts.getValue("morning")
        assertEquals("另一稿", edit.writing)
        assertEquals("第一稿", edit.clearInput().writing)
        assertTrue(edit.menu.categories.isEmpty())
        assertTrue(current.menus.single().categories.isEmpty())
        for (copy in listOf(current.menus.single().dishes.single(), edit.inputDish(),
            edit.clearInput().inputDish(), edit.looseDishes().single())) {
            assertTrue(copy.groups.isEmpty() && copy.flavors.isEmpty() &&
                copy.methods.isEmpty() && copy.ingredients.isEmpty())
            assertEquals(setOf("a"), copy.tagIds)
        }
        val empty = MenuCodec.decode(MenuCodec.encode(TagCatalog(current).remove("shop")!!))
        assertTrue(empty.tagLibrary.isEmpty())
        assertTrue(empty.menus.single().tagFacets().isEmpty())
        assertTrue(empty.drafts.getValue("morning").menu.tagFacets().isEmpty())
        assertEquals("生煎包", empty.menus.single().dishes.single().name)
        val customOnly = TagCatalog(empty).createGroup("营业时段")!!
        assertEquals("营业时段", customOnly.tagLibrary.single().name)
        assertEquals("营业时段", customOnly.menus.single().tagFacets().single().name)
    }

    @Test fun activeCategoryAndFlavorRulesStillBlockBuiltInGroupRemoval() {
        val category = "menu.category"
        val flavor = "shiyun:facet/flavor"
        val panel = Measure("morning", PortionEdit(false, mapOf(UNGROUPED to 1)), false)
        assertNull(TagCatalog(book, panel).remove(category))
        val advanced = Combination("甜点", whole = TagRule(any = setOf("shiyun:tag/sweet")))
        assertNull(TagCatalog(book.edit(EditBasket(early, advanced))).remove(flavor))
        val shared = book.tune("morning", PortionEdit(true, emptyMap(), sameFacet = flavor))
        assertNull(TagCatalog(shared).remove(flavor))
    }

    @Test fun undoRestoresAssociationsOnceOnlyIfTheActualSavedSnapshotIsStillCurrent() {
        for ((group, tag) in listOf("menu.category" to null, "shop" to "a")) {
            val removed = TagCatalog(book).remove(group, tag)!!
            val action = TagUndo("已删除", book, removed)
            assertFalse(action.restore(removed) { false })
            var restored: FamilyLobby? = null
            assertTrue(action.restore(removed) { restored = it; true })
            assertEquals(book, restored)
            assertFalse(action.restore(removed) { fail("不能撤销两次"); true })
            val later = TagCatalog(removed).createGroup("温度")!!
            val stale = TagUndo("已删除", book, removed)
            assertFalse(stale.restore(later) { fail("不能覆盖后续编辑"); true })
        }
    }

    @Test fun resettingDefaultsAfterDeletionFillsOnlyMissingDefinitionsAndDoesNotRetagFood() {
        val named = TagCatalog(book).rename("shiyun:facet/flavor", "shiyun:tag/light", "清爽")!!
        val clipped = TagCatalog(named).remove("shiyun:facet/flavor", "shiyun:tag/sweet")!!
        val stripped = TagCatalog(clipped).remove("menu.category")!!
        val reset = stripped.restoreTagDefaults()
        assertTrue(reset.tagLibrary.any { it.id == "menu.category" })
        val flavor = reset.tagLibrary.single { it.id == "shiyun:facet/flavor" }
        assertEquals("清爽", flavor.tags["shiyun:tag/light"])
        assertEquals("香甜", flavor.tags["shiyun:tag/sweet"])
        assertEquals(shops, reset.tagLibrary.single { it.id == "shop" })
        assertTrue(reset.menus.all { it.dishes.single().groups.isEmpty() })
        assertTrue(reset.drafts.getValue("morning").inputDish().groups.isEmpty())
        assertEquals(setOf("a"), reset.menus.first().dishes.single().tagIds)
        assertEquals(reset, reset.restoreTagDefaults())
    }
}
