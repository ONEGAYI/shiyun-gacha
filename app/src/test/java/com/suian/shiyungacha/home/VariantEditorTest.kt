package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class VariantEditorTest {
    @get:Rule val temp = TemporaryFolder()
    private val temperature = DishFacet("temp", "温度", mapOf("ice" to "冰", "hot" to "热"), single = true)
    private val sugar = DishFacet("sugar", "甜度", mapOf("none" to "无糖", "sweet" to "加糖"))
    private val ice = DishVariant("a", setOf("ice", "none"))
    private val hot = DishVariant("b", setOf("hot"), 0L, VariantAppearance(photo = "hot.jpg"))
    private val soy = MenuDish("soy", "豆浆", photo = "soy.jpg", adoption = DishAdoption(),
        priceFen = 350L, variants = listOf(ice, hot), defaultVariantId = "b")
    private val draft = EditBasket(MealMenu("m", Meal.BREAKFAST, "早市", categoriesFor(Meal.BREAKFAST),
        dishes = listOf(soy), facets = listOf(temperature, sugar)), Combination())

    private fun reopen(value: EditBasket) =
        MenuCodec.decode(MenuCodec.encode(FamilyLobby().edit(value))).latestDraft!!

    @Test fun copyingRekeysEachVariantAndItsStarWithoutChangingTheOriginalOrLosingPriceAndPhoto() {
        val copy = reopen(draft.copyDish(soy)).typeDishName("黑豆浆")
        val saved = copy.acceptDish()!!.menu.dishes
        assertEquals(soy, saved.first())
        val other = saved.last()
        assertNotEquals(soy.id, other.id)
        val (first, second) = other.variants
        assertTrue(first.id.isNotBlank() && second.id.isNotBlank())
        assertNotEquals(first.id, second.id)
        assertTrue(other.variants.none { it.id == "a" || it.id == "b" })
        assertEquals(second.id, other.defaultVariantId)
        assertEquals(350L, other.priceFen)
        assertEquals(ice.copy(id = first.id), first)
        assertEquals(hot.copy(id = second.id), second)
    }

    @Test fun unfinishedOrConflictingRowsCanBeResumedButNotAccepted() {
        val duplicate = hot.copy(tagIds = setOf("none", "ice"))
        for (bad in listOf(
            soy.copy(variants = listOf(ice, duplicate)),
            soy.copy(variants = listOf(ice, hot.copy(tagIds = emptySet()))),
            soy.copy(variants = listOf(ice, hot.copy(tagIds = setOf("gone")))),
            soy.copy(tagIds = setOf("ice")),
            soy.copy(defaultVariantId = "missing"),
        )) {
            val resumed = reopen(draft.writeDish(bad))
            assertEquals(bad, resumed.inputDish())
            assertNull(resumed.acceptDish())
            assertNull(resumed.acceptDish(null, another = true))
            assertEquals(soy, resumed.writeDish(soy).acceptDish()!!.menu.dishes.single())
        }
    }

    @Test fun oldCategoryRemovalCannotLeaveDanglingReferencesInAnyEditorSlot() {
        val withGroup = soy.copy(variants = listOf(ice.copy(tagIds = setOf("饮品")), hot))
        val selected = draft.copy(menu = draft.menu.copy(dishes = listOf(withGroup)))
        val typing = draft.writeDish(withGroup.copy(id = "", name = "新豆浆"))
        for (basket in listOf(selected, selected.toggleDish(withGroup), typing, typing.writeDish(soy))) {
            assertNull(reopen(basket).removeCategory("饮品", emptyMap()))
        }
        assertNotNull(draft.removeCategory("饮品", emptyMap()))
    }

    @Test fun pricesKeepUnfinishedTextAcrossEditingAndBatchChangesWithoutAcceptingItAsFreeOrUnknown() {
        val plain = MenuDish("plain", "豆腐脑", adoption = DishAdoption())
        val editing = draft.toggleDish(plain).writeDish(plain)
        for (invalid in listOf("-1", "0.001", "92233720368547758.08", "3.")) {
            val bad = editing.typeDishPrice(invalid)
            val resumed = reopen(bad.writeDish(soy)).clearInput()
            assertEquals(invalid, resumed.dishInput().priceText())
            assertNull(resumed.acceptDish())
            assertNull(resumed.typeDishPrice("").acceptDish()!!.menu.dishes.last().priceFen)
        }
        val pending = draft.writeDish(soy).typeDishPrice("1.").typeDishPrice("0.001", "a")
        val repriced = reopen(pending.mapStoredDishes(repriced = setOf(soy.id)) { it.copy(priceFen = null) })
        assertEquals("", repriced.dishInput().priceText())
        assertEquals("0.001", repriced.dishInput().priceText("a"))
        assertNull(repriced.acceptDish())
        val saved = repriced.typeDishPrice("4.20").typeDishPrice("0", "a").typeDishPrice("", "b")
            .acceptDish()!!.menu.dishes.single()
        assertEquals(420L, saved.priceFen)
        assertEquals(listOf(0L, null), saved.variants.map { it.priceFen })
    }

    @Test fun editsTargetOneStableRowAndRemovingTheStarredRowClearsOnlyThatDefaultAndItsPriceText() {
        val added = draft.typeDishName("红豆浆").addVariant()
        val first = added.inputDish().variants.single().id
        val hotDrink = added.toggleVariantTag(first, "temp", "ice")
            .toggleVariantTag(first, "temp", "hot")
            .toggleVariantTag(first, "sugar", "none")
            .toggleVariantTag(first, PickerAxis.GROUP.id, "饮品")
            .typeDishPrice("2.30", first).toggleDefaultVariant(first)
        val next = reopen(hotDrink.addVariant())
        val second = next.inputDish().variants.last().id
        assertNotEquals(first, second)
        assertEquals(first, next.inputDish().defaultVariantId)
        val two = next.toggleVariantTag(second, "temp", "ice").toggleDefaultVariant(second)
        val both = two.acceptDish()!!.menu.dishes.last()
        assertEquals(second, both.defaultVariantId)
        assertEquals(DishVariant(first, setOf("hot", "none", "饮品"), 230L), both.variants.first())
        assertEquals(DishVariant(second, setOf("ice")), both.variants.last())
        assertTrue(both.groups.isEmpty() && both.tagIds.isEmpty())
        assertNull(two.toggleDefaultVariant(second).inputDish().defaultVariantId)
        val one = reopen(two.typeDishPrice("5.", second)).removeVariant(second)
        val only = one.acceptDish()!!.menu.dishes.last()
        assertNull(only.defaultVariantId)
        assertEquals(listOf(both.variants.first()), only.variants)
        assertTrue(one.removeVariant(first).acceptDish()!!.menu.dishes.last().variants.isEmpty())
    }

    @Test fun onlyInheritedLooksFollowTheDishAndOldPhotoCallbacksNeverTargetADifferentRow() {
        val library = PackLibrary(listOf(temp.baseDefinitions()))
        val id = "shiyun:food/shaomai"
        val borrowed = draft.writeDish(soy).useVariantModel("a", id, library)
        val switched = reopen(borrowed.useCard(library, "new.jpg"))
        val look = switched.inputDish().variants.first().appearance!!
        assertEquals(id, look.foodId)
        assertNotNull(look.reference?.source)
        assertNull(look.photo)
        assertEquals(soy.copy(photo = "new.jpg", variants = listOf(ice.copy(appearance = look), hot)),
            switched.inputDish())
        val signed = switched.setVariantAppearance("a", VariantAppearance())
        val inherited = signed.setVariantAppearance("b", null)
        val saved = reopen(inherited).acceptDish(library)!!.menu.dishes.single()
        assertEquals(VariantAppearance(), saved.variants.first().appearance)
        assertNull(saved.variants.last().appearance)
        assertEquals("new.jpg", saved.photo)
        val removed = borrowed.removeVariant("a")
        assertEquals(removed, removed.setVariantAppearance("a", VariantAppearance(photo = "late.jpg")))
    }
}
