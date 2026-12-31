package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class ConditionEditTest {
    private val shops = DishFacet("shop", "店铺", mapOf("east" to "东门", "west" to "西门"),
        single = true, draw = true)
    private val menu = MealMenu("m", Meal.BREAKFAST, "上学路上", categoriesFor(Meal.BREAKFAST),
        facets = listOf(shops))

    @Test fun sharedShopIsNotAFixedShopAndEitherCanBeSavedForOnePortion() {
        val open = MealPath(FamilyLobby().save(menu)).edit().measure()
        val anyShop = open.panel!!.amount.withWhole(TagRule(), "shop")
        assertEquals(1, anyShop.amount)
        assertEquals(Combination(sameFacet = "shop"), anyShop.combination)
        val saved = open.tune(anyShop.copy(name = "同一家")).keepPreset().toEditor().save()
        val again = MealPath(MenuCodec.decode(MenuCodec.encode(saved.lobby))).measure()
        assertEquals(Combination(name = "同一家", sameFacet = "shop"), again.panel!!.amount.combination)

        val east = again.panel!!.amount.withWhole(TagRule(all = setOf("east")), null)
        assertEquals(Combination(whole = TagRule(all = setOf("east"))), east.combination)
        assertEquals("shop", again.tune(east).closePanel().menu!!.defaultCombination.sameFacet)
        assertEquals(Combination(), east.withWhole(TagRule(), null).combination)
    }

    @Test fun addingEditingAndRemovingPortionsKeepsIdenticalRowsIndependent() {
        val common = TagRule(none = setOf("west"))
        val rule = TagRule(any = setOf("主食", "点心"))
        val start = PortionEdit.from(Combination("赶车", mapOf("饮品" to 1), whole = common,
            sameFacet = "shop"), allow = true)
        val a = start.withPart(null, rule, 2) { "a" }
        assertFalse(a.allowRepeat)
        assertNull(a.preset)
        val b = a.withPart(null, rule, 1) { "b" }
        assertEquals(mapOf("饮品" to 1, "a" to 2, "b" to 1), b.counts)
        val stricter = rule.copy(all = setOf("east"))
        val edited = b.withPart("b", stricter, 3).adjust("a", 0)
        assertEquals(Combination(counts = mapOf("饮品" to 1, "b" to 3), whole = common,
            parts = mapOf("b" to stricter), sameFacet = "shop"), edited.combination)
        assertEquals(4, edited.amount)
        assertTrue(MealPath(FamilyLobby().save(menu)).measure(edited.combination).lostGroups.isEmpty())
    }

    @Test fun refiningACategoryKeepsItsPositionAndDoesNotSilentlyRequireItAfterDeselectingIt() {
        val start = PortionEdit.from(Combination("赶车", linkedMapOf("主食" to 1, "饮品" to 2)))
        val original = start.partRule("主食")
        assertEquals(TagRule(all = setOf("主食")), original)
        assertEquals(start, start.withPart("主食", original, 1))
        val east = TagRule(all = setOf("east"))
        val changed = start.withPart("主食", east, 2) { "new" }
        assertEquals(listOf("new", "饮品"), changed.counts.keys.toList())
        assertEquals(mapOf("new" to east), changed.parts)
        assertEquals(2, changed.counts["new"])
        assertEquals(2, changed.adjust("主食", 1).counts["new"])
    }

    @Test fun aSmallerTableDropsOnlyTheRemovedRowsRulesAndNeverRevivesThem() {
        val drink = TagRule(all = setOf("饮品"))
        val start = Combination("周末", mapOf("主食" to 1, "a" to 2, "b" to 1),
            whole = TagRule(none = setOf("west")), parts = mapOf("a" to drink, "b" to TagRule(all = setOf("点心"))),
            sameFacet = "shop")
        val edited = PortionEdit.from(start, allow = true).copy(name = "小份")
        val smaller = edited.reduceTo(mapOf("主食" to 1, "a" to 1))
        assertEquals(start.copy(name = "", counts = mapOf("主食" to 1, "a" to 1),
            parts = mapOf("a" to drink)), smaller.combination)
        assertEquals("小份", smaller.name)
        assertFalse(smaller.allowRepeat)
        assertEquals(mapOf("主食" to 1), smaller.withPart("a", TagRule(), 0).counts)
        assertTrue(smaller.withPart("a", TagRule(), 0).parts.isEmpty())
    }

    @Test fun changingTheModeMovesTheTagWithoutContradictorySelections() {
        val start = TagRule(all = setOf("主食", "east"))
        val fixed = start.toggleCondition(shops, "west", ConditionMode.ALL)
        assertEquals(TagRule(all = setOf("主食", "west")), fixed)
        val either = fixed.toggleCondition(shops, "east", ConditionMode.ANY)
            .toggleCondition(shops, "west", ConditionMode.ANY)
        assertEquals(TagRule(all = setOf("主食"), any = setOf("east", "west")), either)
        val notEast = either.toggleCondition(shops, "east", ConditionMode.NONE)
        assertEquals(TagRule(all = setOf("主食"), any = setOf("west"), none = setOf("east")), notEast)
        assertEquals(TagRule(all = setOf("主食"), any = setOf("west")),
            notEast.toggleCondition(shops, "east", ConditionMode.NONE))
    }

    @Test fun onlyEnabledDrawGroupsAreOfferedAndSharingDoesNotCountUntaggedDishes() {
        val items = listOf(
            MenuDish("a", "肉包", groups = setOf("主食"), tagIds = setOf("east")),
            MenuDish("b", "菜包", groups = setOf("主食"), tagIds = setOf("west")),
            MenuDish("c", "豆浆", groups = setOf("饮品")),
        )
        val choices = ConditionChoices(menu.copy(dishes = items, facets = listOf(
            shops, DishFacet("county", "地区", mapOf("n" to "北区"), enabled = false, draw = true),
            DishFacet("scene", "适用", mapOf("e" to "外带"), draw = false),
        )))
        assertEquals(listOf("menu.category", "shop"), choices.facets.map { it.id })
        assertEquals(3, choices.eligible(TagRule(), null).size)
        assertEquals(2, choices.eligible(TagRule(), "shop").size)
        val filter = TagRule(none = setOf("east"))
        assertEquals(1, choices.eligible(filter, "shop").size)
        assertEquals("同一店铺\n排除：东门", choices.summary(filter, "shop"))
        assertFalse(choices.canUse(TagRule(all = setOf("n")), null))
        assertFalse(choices.canUse(TagRule(), "scene"))
    }

    @Test fun previewCountsDishesOnceAndAppliesWholePartAndSharedTagsOnOneRealRow() {
        val service = DishFacet("service", "用餐", mapOf("here" to "堂食", "away" to "外卖"), draw = true)
        val bun = MenuDish("a", "肉包", groups = setOf("主食"), variants = listOf(
            DishVariant("1", setOf("east", "here")),
            DishVariant("2", setOf("west", "away")),
        ))
        val milk = MenuDish("b", "豆浆", variants = listOf(
            DishVariant("3", setOf("east", "here")),
            DishVariant("4", setOf("away")),
        ))
        val choices = ConditionChoices(menu.copy(facets = listOf(shops, service), dishes = listOf(bun, milk)))
        val east = TagRule(all = setOf("east"))
        val away = TagRule(all = setOf("away"))
        assertEquals(2, choices.eligible(TagRule(), null).size)
        assertEquals(2, choices.eligible(east, "shop").size)
        assertEquals(0, choices.eligible(east, null, away).size)
        assertEquals(1, choices.eligible(TagRule(), "shop", away).size)
        assertEquals(1, choices.eligible(TagRule(none = setOf("east")), "shop", away).size)
    }

    @Test fun onlyAnExplicitVariantConditionCanDisplaceADefaultForThePreview() {
        val bun = MenuDish("a", "肉包", groups = setOf("主食"), variants = listOf(
            DishVariant("cheap", setOf("east"), priceFen = 900L),
            DishVariant("usual", setOf("west"), priceFen = 1500L),
        ), defaultVariantId = "usual")
        val tea = MenuDish("b", "茶", variants = listOf(
            DishVariant("free", setOf("饮品"), priceFen = 0L),
            DishVariant("unknown", setOf("点心")),
        ))
        val choices = ConditionChoices(menu.copy(dishes = listOf(bun, tea)))
        fun count(tag: String, limit: Long?) =
            choices.eligible(TagRule(), null, TagRule(all = setOf(tag)), budgetFen = limit).size
        assertEquals(0, count("主食", 1000L))
        assertEquals(1, count("east", 1000L))
        assertEquals(1, count("饮品", 0L))
        assertEquals(0, count("点心", 1000L))
        assertEquals(1, count("点心", null))
        assertEquals(0, count(UNGROUPED, null))
    }

    @Test fun twoUnrestrictedPortionsFromOneShopRemainAnExplicitRowAfterSaving() {
        val open = MealPath(FamilyLobby().save(menu)).measure()
        val initial = open.panel!!.amount
        assertTrue(initial.conditionRows().isEmpty())
        val shared = initial.withWhole(TagRule(), "shop")
        val quick = shared.conditionRows().single()
        assertEquals(1, quick.count)
        assertEquals(TagRule(), quick.rule)
        val anyTwo = shared.withPart(quick.id, quick.rule, quick.count + 1) { "both" }
        val saved = open.tune(anyTwo.copy(name = "两份")).keepPreset().closePanel()
        val restored = MealPath(MenuCodec.decode(MenuCodec.encode(saved.lobby))).measure().panel!!.amount
        assertEquals(Combination("两份", mapOf("both" to 2),
            parts = mapOf("both" to TagRule()), sameFacet = "shop"), restored.combination)
        assertEquals(2, restored.conditionRows().single().count)
        assertEquals("任选", ConditionChoices(menu).summary(restored.partRule("both")))
        assertTrue(menu.supports(restored.combination))
    }

    @Test fun ungroupedIsSelectableButNotARealSharedCategory() {
        val choices = ConditionChoices(menu.copy(dishes = listOf(
            MenuDish("a", "小面", groups = setOf("主食")),
            MenuDish("b", "拌菜"),
            MenuDish("c", "冰水", groups = setOf(UNGROUPED)),
        )))
        assertEquals(2, choices.eligible(TagRule(all = setOf(UNGROUPED)), null).size)
        assertEquals(listOf(setOf("主食")), choices.eligible(TagRule(), "menu.category"))
    }

    @Test fun aRowIdEqualToACategoryNeverMakesTheCategoryStepperEditThatRow() {
        val west = TagRule(all = setOf("west"))
        val imported = Combination(counts = linkedMapOf("主食" to 2, "饮品" to 1), parts = mapOf("主食" to west))
        val start = PortionEdit.from(imported)
        assertEquals(0, start.categoryCount("主食"))
        assertEquals(1, start.categoryCount("饮品"))
        val more = start.withCategoryCount("主食", 1) { "moved" }
        assertEquals(listOf("moved", "饮品", "主食"), more.counts.keys.toList())
        assertEquals(1, more.categoryCount("主食"))
        assertEquals(2, more.conditionRows().single().count)
        assertEquals(mapOf("moved" to west), more.parts)
    }
}
