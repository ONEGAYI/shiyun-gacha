package com.suian.shiyungacha

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class VariantContractTest {
    private val shop = DishFacet("shop", "店铺", mapOf("canteen" to "食堂", "street" to "楼下"), single = true, draw = true)
    private val size = DishFacet("size", "大小", mapOf("s" to "小份", "l" to "大份"), single = true, draw = true)
    private val small = DishVariant("small", setOf("canteen", "s"), 900, VariantAppearance(photo = "photo.jpg"))
    private val large = DishVariant("large", setOf("street", "l"))
    private val noodle = MenuDish("a", "牛肉面", groups = setOf("主食"), foodId = "shiyun:food/coffee",
        priceFen = 1500, variants = listOf(small, large), defaultVariantId = "large")
    private val plan = Combination("工作餐", mapOf("主食" to 1), budgetFen = 1000)
    private val menu = MealMenu("m", Meal.LUNCH, "楼下", categoriesFor(Meal.LUNCH), listOf(noodle),
        listOf(plan), plan.name, listOf(shop, size))

    @Test fun priceInFenHasNoRoundingAndUnknownIsNotFree() {
        for (value in listOf("", "-1", "NaN", "3.001", "3e2", "12.0.0", "92233720368547758.08"))
            assertNull(value, parseYuan(value))
        assertEquals(0L, parseYuan("0"))
        assertEquals(105L, parseYuan("1.05"))
        assertEquals(310L, parseYuan("3.1"))
        assertEquals("¥1.05", formatFen(105))
        assertEquals("", fenInput(null))
        assertEquals(345L, parseYuan(fenInput(345)))
        val unknown = noodle.copy(priceFen = null)
        assertNull(menu.optionsFor(unknown).last().priceFen)
        assertEquals(0L, menu.optionsFor(unknown.copy(priceFen = 0)).last().priceFen)
    }

    @Test fun neverCrossRowsOrChangeDefaultBecauseOfPrice() {
        assertNull(menu.variantError(noodle))
        val options = menu.optionsFor(noodle)
        assertEquals(2, options.size)
        assertEquals(setOf("主食", "canteen", "s"), options.first().tags)
        assertEquals("photo.jpg", options.first().photo)
        assertNull(options.first().foodId)
        assertEquals(noodle.foodId, options.last().foodId)
        assertEquals(900L, options.first().priceFen)
        assertEquals(1500L, options.last().priceFen)
        assertEquals("食堂 · 小份", options.first().label)
        fun find(vararg ids: String) = menu.drawingOptions(noodle, TagRule(), TagRule(ids.toSet()))
        assertTrue(find("street", "s").isEmpty())
        assertEquals(large, find("主食").single().variant)
        assertEquals(small, find("s").single().variant)
        assertEquals(2, menu.drawingOptions(noodle, TagRule(), TagRule(), changeVariant = true).size)
        assertEquals(1, menu.optionsFor(MenuDish("t", "茶")).size)
    }

    @Test fun combinationsAreUniqueWithinTheDishAndRespectPublicTags() {
        val reordered = small.copy(id = "another", tagIds = setOf("s", "canteen"), priceFen = 1000)
        assertNotNull(menu.variantError(noodle.copy(variants = noodle.variants + reordered)))
        assertNotNull(menu.variantError(noodle.copy(tagIds = setOf("street"))))
        assertNotNull(menu.variantError(noodle.copy(defaultVariantId = "gone")))
        assertNotNull(menu.variantError(noodle.copy(variants = listOf(large.copy(tagIds = emptySet())))))
        val sign = large.copy(appearance = VariantAppearance())
        assertNull(menu.optionsFor(noodle.copy(variants = listOf(sign))).single().foodId)
    }

    @Test fun staleImportCannotPersistADeletedVariantTag() {
        val invalid = noodle.copy(variants = listOf(large.copy(tagIds = setOf("removed"))))
        val file = menu.copy(dishes = listOf(invalid))
        val route = MealPath(FamilyLobby().registerDefinitions(PackLibrary()))
        assertThrows(MenuFileError::class.java) { route.previewImport(file) }
        assertNull(route.importCopy(file))
    }

    @Test fun menuDraftPlanAndTransientBudgetRoundTripIndependently() {
        val temporary = PortionEdit.from(plan).copy(budgetFen = 0)
        val book = FamilyLobby().save(menu).edit(EditBasket(menu, plan).writeDish(noodle)).tune(menu.id, temporary)
        val reopened = MenuCodec.decode(MenuCodec.encode(book))
        assertEquals(book, reopened)
        assertEquals(noodle, reopened.begin().inputDish())
        assertEquals(0L, reopened.tuning.getValue(menu.id).combination.budgetFen)
        assertEquals(1000L, reopened.active!!.defaultCombination.budgetFen)
        val ancient = MenuCodec.dish(JSONObject("""{"id":"old","name":"旧菜"}"""))
        assertTrue(ancient.variants.isEmpty())
        assertNull(ancient.priceFen)
        val bad = MenuCodec.dish(noodle).put("priceFen", 1.5)
        assertThrows(IllegalArgumentException::class.java) { MenuCodec.dish(bad) }
    }
}
