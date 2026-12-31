package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MealIntentTest {
    private val base = MealMenu("am", Meal.BREAKFAST, "早市", categoriesFor(Meal.BREAKFAST))
    private val store = DishFacet("store", "店铺", mapOf("s1" to "楼下", "s2" to "食堂"), single = true, draw = true)
    private val plan = Combination("上班", mapOf("a" to 1, "饮品" to 1),
        whole = TagRule(none = setOf("s2")), parts = mapOf("a" to TagRule(all = setOf("主食"),
            any = setOf("shiyun:tag/light", "shiyun:tag/sweet"))), sameFacet = "store")
    private val tagged = base.copy(facets = listOf(store,
        DishFacet(PickerAxis.FLAVOR.id, "口味", PickerAxis.FLAVOR.legacy, draw = true)))

    @Test fun differentNamesShareAnAppearanceButKeepTheirOwnTagsAndIdentity() {
        val a = MenuDish("a", "葱油饼", foodId = "test:food/bing")
        val b = tagged.withTags(a.copy(id = "b", name = "酥油饼", adoption = DishAdoption()),
            setOf("主食", "shiyun:tag/light", "s1"))
        assertEquals(setOf("主食", "shiyun:tag/light", "s1"), tagged.tagsOf(b))
        assertEquals(setOf("清淡"), b.flavors)
        assertTrue(plan.parts.getValue("a").matches(tagged.tagsOf(b)))
        assertFalse(plan.parts.getValue("a").matches(setOf("主食")))
        assertFalse(plan.whole.matches(setOf("主食", "s2")))
        val menu = tagged.copy(dishes = listOf(a,b))
        assertTrue(menu.hasDishName("　酥油饼  "))
        assertFalse(menu.hasDishName("酥油饼", "b"))
        assertEquals(menu, MenuCodec.menu(MenuCodec.menu(menu)))
    }

    @Test fun pendingTuningPresetAndPersonalOverridesSurviveOfflineReopen() {
        val adopted = DishAdoption("test:food/noodle", mapOf("name" to setOf("原名"), "store" to setOf("s1")), setOf("name"))
        val menu = tagged.copy(presets = listOf(plan), selected = plan.name,
            dishes = listOf(MenuDish("d", "汤面", tagIds = setOf("s1"), adoption = adopted)))
        val book = FamilyLobby(menus = listOf(menu), tagLibrary = listOf(store))
            .edit(EditBasket(menu, plan)).tune(menu.id, PortionEdit.from(plan))
        val saved = MenuCodec.decode(MenuCodec.encode(book))
        assertEquals(book, saved)
        val route = MealPath(saved).measure()
        assertTrue(route.lostGroups.isEmpty())
        assertEquals(plan, route.panel!!.amount.combination)
        assertTrue(route.panel!!.amount.adjust("a", 0).combination.parts.isEmpty())
        assertFalse(menu.supports(plan.copy(sameFacet = "missing")))
        assertFalse(menu.supports(plan.copy(whole = TagRule(none = setOf("missing")))))
        assertTrue(menu.supports(plan))
    }

    @Test fun sharedDefinitionsPreserveMenuSwitchesAndDoNotAutoEnableDrawingElsewhere() {
        val book = FamilyLobby(tagLibrary = listOf(store))
        val draft = book.begin()
        val other = draft.menu.tagFacets().single { it.id == store.id }
        assertFalse(other.draw)
        assertEquals("楼下", other.tags["s1"])
        assertEquals(setOf("menu.category"), draft.menu.tagFacets().filter { it.draw }.map { it.id }.toSet())
    }

    @Test fun addingATagMakesItReusableButDoesNotEnableDrawingInOtherMenus() {
        val other = base.copy(id = "second")
        val opened = MealPath(FamilyLobby(menus = listOf(base, other))).edit()
        val changed = opened.change(opened.basket!!.copy(menu = tagged))
        assertTrue(changed.basket!!.menu.tagFacets().single { it.id == store.id }.draw)
        val saved = changed.save().lobby
        val restored = MenuCodec.decode(MenuCodec.encode(saved))
        val elsewhere = restored.begin(id = "second").menu.tagFacets().single { it.id == store.id }
        assertFalse(elsewhere.draw)
        assertEquals(store.tags, elsewhere.tags)
    }

    @Test fun orderIsPartOfVisibleStateAcrossAnOfflineRestart() {
        val moved = store.copy(tags = store.tags.toList().reversed().toMap())
        assertNotEquals(store, moved)
        val p = plan.copy(counts = linkedMapOf("饮品" to 1, "a" to 1))
        val book = FamilyLobby(tagLibrary = listOf(moved)).tune("x", PortionEdit.from(p))
        val after = MenuCodec.decode(MenuCodec.encode(book))
        assertEquals(listOf("s2", "s1"), after.tagLibrary.single().tags.keys.toList())
        assertEquals(listOf("饮品", "a"), after.tuning.getValue("x").counts.keys.toList())
    }

    @Test fun importingAnUnrelatedTagWithACollidingIdDoesNotRenameTheOriginal() {
        val book = FamilyLobby(menus = listOf(tagged), tagLibrary = listOf(store))
        val other = store.copy(name = "品牌", tags = mapOf("s1" to "山谷"))
        val imported = base.copy(id = "incoming", name = "别人的早市", facets = listOf(other),
            dishes = listOf(MenuDish("d", "咖啡", tagIds = setOf("s1"))),
            presets = listOf(Combination("常喝", whole = TagRule(all = setOf("s1")), sameFacet = "store")))
        val after = MealPath(book).importCopy(imported)!!.lobby
        val arrived = after.active!!
        val brand = arrived.tagFacets().single { it.name == "品牌" }
        assertNotEquals("store", brand.id)
        assertNotEquals("s1", brand.tags.keys.single())
        assertEquals(brand.tags.keys, arrived.dishes.single().tagIds)
        assertEquals(brand.tags.keys, arrived.presets.single().whole.all)
        assertEquals(brand.id, arrived.presets.single().sameFacet)
        assertEquals("楼下", after.tagLibrary.single { it.id == "store" }.tags["s1"])
    }

    @Test fun libraryRefreshKeepsEditedNamesAndDoesNotReintroduceDeletedDefaults() {
        val library = PackLibrary()
        val original = FamilyLobby().registerDefinitions(library)
        val changed = original.copy(tagLibrary = original.tagLibrary.map { facet ->
            when (facet.id) {
                PickerAxis.GROUP.id -> facet.copy(tags = facet.tags - "蛋品")
                PickerAxis.FLAVOR.id -> facet.copy(tags = (facet.tags - "shiyun:tag/light") + ("shiyun:tag/sweet" to "甜"))
                else -> facet
            }
        })
        val reopened = MenuCodec.decode(MenuCodec.encode(changed)).registerDefinitions(library)
        val menu = reopened.begin().menu
        assertTrue(menu.categories.none { it.id == "蛋品" })
        val flavors = menu.tagFacets().single { it.id == PickerAxis.FLAVOR.id }
        assertFalse("shiyun:tag/light" in flavors.tags)
        assertEquals("甜", flavors.tags["shiyun:tag/sweet"])
    }

    @Test fun changingACategoryDoesNotLoseUnknownImportedFlavors() {
        val d = MenuDish("a", "烧饼", flavors = setOf("酱香", "清淡"))
        val edited = base.withTags(d, setOf("主食"))
        assertEquals(setOf("酱香"), edited.flavors)
    }

    @Test fun simpleModeWithWholeConstraintsIsStillANamedPreset() {
        val plan = Combination("楼下任选", whole = TagRule(all = setOf("s1")))
        val menu = tagged.copy(presets = listOf(plan), selected = plan.name)
        val restored = MealPath(FamilyLobby(menus = listOf(menu))).edit().measure().toEditor()
        assertEquals(plan, restored.basket!!.plan)
        assertEquals(plan.name, restored.menu!!.selected)
    }

    @Test fun acceptingAnUpdateBeforeTypingDoesNotResaveAnOldMenu() {
        val dish = MenuDish("a", "包子")
        val before = base.copy(dishes = listOf(dish))
        val route = MealPath(FamilyLobby(menus = listOf(before))).edit()
        val after = before.copy(dishes = listOf(dish.copy(name = "鲜肉包")))
        val next = route.withBook(route.lobby.copy(menus = listOf(after)))
        assertEquals(after, next.basket!!.menu)
        assertEquals(after, next.save().lobby.active)
        val writing = route.change(route.basket!!.copy(writing = "馄饨"))
        val resumed = writing.withBook(writing.lobby.copy(menus = listOf(after)))
        assertEquals("馄饨", resumed.basket!!.writing)
    }

    @Test fun incomingCategoryConflictsKeepBothMeaningsAndPreserveThePlan() {
        val home = FamilyLobby().registerDefinitions(PackLibrary())
        val incoming = base.copy(categories = listOf(MenuCategory("主食", "家乡菜")),
            dishes = listOf(MenuDish("a", "面", groups = setOf("主食"))),
            presets = listOf(Combination("家里的味道", mapOf("主食" to 2))))
        val saved = MealPath(home).importCopy(incoming)!!.lobby
        val received = saved.active!!
        val category = received.categories.single()
        assertEquals("家乡菜", category.name)
        assertNotEquals("主食", category.id)
        assertEquals(setOf(category.id), received.dishes.single().groups)
        assertEquals(mapOf(category.id to 2), received.presets.single().counts)
        assertEquals("主食", saved.tagLibrary.single { it.id == "menu.category" }.tags["主食"])
    }

    @Test fun numberedCopiesStayExportableAndPreserveUnicode() {
        val long = "面".repeat(1020) + "🍜大碗"
        val dishes = listOf(MenuDish("a", long), MenuDish("b", long))
        val copy = base.copy(dishes = dishes).uniqueDishNames().dishes.last()
        assertEquals("面".repeat(1020) + "（2）", copy.name)
    }

    @Test fun importedPackDimensionsAreAvailableForFindingDishesButDrawingIsOptIn() {
        val cuisine = DishFacet("china:facet/cuisine", "菜系", mapOf("china:tag/cantonese" to "粤菜"))
        val menu = base.withLibrary(listOf(cuisine))
        val actual = menu.tagFacets().single { it.id == cuisine.id }
        assertTrue(actual.enabled)
        assertFalse(actual.draw)
        val hidden = menu.copy(facets = listOf(actual.copy(enabled = false)))
        assertFalse(hidden.withLibrary(listOf(cuisine)).facets.single().enabled)
    }

    @Test fun retainedNamesNeverOverwriteAnExistingNumberedDish() {
        val menu = base.copy(dishes = listOf("饼", "饼", "饼（2）").mapIndexed { i, n -> MenuDish("d$i", n) })
        assertEquals(listOf("饼","饼（3）","饼（2）"), menu.uniqueDishNames().dishes.map { it.name })
    }
}
