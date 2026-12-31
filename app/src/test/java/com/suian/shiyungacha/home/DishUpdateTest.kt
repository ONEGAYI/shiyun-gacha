package com.suian.shiyungacha

import org.json.JSONArray
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class DishUpdateTest {
    @get:Rule val temp = TemporaryFolder()
    private val dishId = "lake:food/roll"
    private val otherId = "lake:food/rice"
    private val group = "menu.category"
    private val flavor = "shiyun:facet/flavor"
    private val method = "shiyun:facet/method"
    private val ingredient = "shiyun:facet/ingredient"
    private val cuisine = "lake:facet/cuisine"

    private fun library(
        name: String = "虾仁肠粉", category: String = "点心",
        tags: List<String> = listOf("shiyun:tag/savory", "shiyun:tag/steamed", "shiyun:tag/seafood"),
        binding: String? = "cantonese",
    ): PackLibrary {
        val archive = temp.newFile()
        ZipOutputStream(archive.outputStream()).use { zip ->
            fun put(path: String, json: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(json.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"@lake/shop","name":"小摊","version":"1.0.0","authors":["甲"]}""")
            put("assets/lake/food/roll/food.json", """{"name":"$name","categories":["$category"],"tags":${JSONArray(tags)}}""")
            put("assets/lake/food/rice/food.json", """{"name":"米饭"}""")
            fun facet(id: String, label: String, vararg choices: Pair<String, String>) {
                put("assets/" + id.replace(':', '/') + ".json", """{"name":"$label"}""")
                for ((tag, value) in choices) {
                    put("assets/" + id.substringBefore(':') + "/tag/$tag.json", """{"name":"$value","facet":"$id"}""")
                }
            }
            facet(flavor, "口味", "savory" to "咸鲜", "light" to "清淡")
            facet(method, "做法", "steamed" to "蒸制", "fried" to "油炸")
            facet(ingredient, "食材", "seafood" to "水产", "meat" to "肉类")
            facet(cuisine, "菜系", "cantonese" to "粤菜", "hunan" to "湘菜")
            if (binding != null) put("assets/lake/bindings/roll.json", """{"lake:tag/$binding":["$dishId"]}""")
        }
        return PackLibrary(listOf(PackArchive.read(archive)))
    }

    @Test fun quickPickAndUpdatesSkipDisabledGroupsJustLikeTheEditor() {
        val pack = library()
        val menu = FamilyLobby().registerDefinitions(pack).begin().menu
        val disabled = menu.copy(facets = menu.facets.map {
            if (it.id in setOf(flavor, group, cuisine)) it.copy(enabled = false, draw = false) else it
        })
        val preview = disabled.stock(library = pack).single { it.foodId == dishId }
        val basket = EditBasket(disabled, Combination()).pickDish(preview, pack)!!
        val dish = basket.menu.dishes.single()
        assertTrue(dish.flavors.isEmpty())
        assertTrue(dish.groups.isEmpty())
        assertTrue(dish.tagIds.isEmpty())
        assertEquals(setOf("蒸制"), dish.methods)
        val existing = dish.copy(flavors = setOf("咸鲜"))
        val update = library(tags = listOf("shiyun:tag/light"))
        val row = disabled.comparePreset(existing, update)!!
        assertNotNull(row.fields.single { it.key == flavor }.blocked)
        assertTrue(flavor !in row.defaults)
        assertEquals(existing.flavors, disabled.applyPresetFields(existing, row.values, setOf(flavor)).second.flavors)
    }

    @Test fun presetsUseResolvedTagIdsIncludingLinksRatherThanLocalLabelsOrAppearance() {
        val pack = library()
        assertEquals(mapOf(
            "name" to setOf("虾仁肠粉"), "menu.category" to setOf("点心"),
            "shiyun:facet/flavor" to setOf("shiyun:tag/savory"),
            "shiyun:facet/method" to setOf("shiyun:tag/steamed"),
            "shiyun:facet/ingredient" to setOf("shiyun:tag/seafood"),
            "lake:facet/cuisine" to setOf("lake:tag/cantonese"),
        ), pack.presetValues(dishId))
        assertEquals(setOf("name", group, flavor, method, ingredient), pack.presetValues(otherId).keys)
        assertTrue(pack.presetValues("absent:food/roll").isEmpty())
    }

    private val cuisineGroup = DishFacet(cuisine, "菜系",
        mapOf("lake:tag/cantonese" to "粤菜", "lake:tag/hunan" to "湘菜"))
    private val menu = MealMenu("one", Meal.BREAKFAST, "早茶", categoriesFor(Meal.BREAKFAST),
        facets = listOf(cuisineGroup))

    @Test fun applyingSomeFieldsCreatesOnlyChosenCategoriesAndKeepsUnrelatedValues() {
        val draft = MenuDish("mine", "我家的粉", groups = setOf("主食"), flavors = setOf("清淡"),
            methods = setOf("水煮"), foodId = otherId, adoption = DishAdoption())
        val values = library(category = "蒸点").presetValues(dishId)
        val (same, noName) = menu.applyPresetFields(draft, values, setOf(ingredient, cuisine))
        assertEquals(menu, same)
        assertEquals(draft.copy(ingredients = setOf("水产"), tagIds = setOf("lake:tag/cantonese")), noName)

        val (added, named) = menu.applyPresetFields(draft, values, setOf("name", group, method))
        val newCategory = added.categories.single { it.name == "蒸点" }
        assertTrue(added.categories.containsAll(menu.categories))
        assertEquals(draft.copy(name = "虾仁肠粉", groups = setOf(newCategory.id), methods = setOf("蒸制")), named)
        assertTrue(added.dishes.isEmpty())
    }

    @Test fun aDeletedTagOrTwoPresetsInASingleChoiceGroupNeverCausePartialOverwrite() {
        val dish = MenuDish("mine", "肠粉", tagIds = setOf("lake:tag/hunan"))
        val oneCuisine = menu.copy(facets = listOf(cuisineGroup.copy(single = true)))
        for (values in listOf(setOf("lake:tag/cantonese", "lake:tag/hunan"), setOf("lake:tag/removed"))) {
            assertNotNull(oneCuisine.presetBlock(cuisine, values))
            val (_, kept) = oneCuisine.applyPresetFields(dish, mapOf(cuisine to values), setOf(cuisine))
            assertEquals(dish, kept)
        }
    }

    private fun adopted(pack: PackLibrary) = MenuDish(
        "one", "虾仁肠粉", groups = setOf("点心"), flavors = setOf("咸鲜"), methods = setOf("蒸制"),
        ingredients = setOf("水产"), tagIds = setOf("lake:tag/cantonese"), foodId = otherId,
        adoption = DishAdoption(dishId, pack.presetValues(dishId)),
    )

    @Test fun presetAndPackUpdateCannotAddASingleChoiceThatClashesWithAVariant() {
        val original = library(binding = null)
        val next = library(name = "新肠粉", binding = "hunan")
        val picked = adopted(original).copy(foodId = dishId, tagIds = emptySet(), priceFen = 500L,
            variants = listOf(DishVariant("one", setOf("lake:tag/cantonese"), priceFen = 0L)))
        val saved = menu.copy(facets = listOf(cuisineGroup.copy(single = true)), dishes = listOf(picked))
        val book = FamilyLobby().save(saved)
        val row = book.dishUpdates(next).single()
        val blocked = row.fields.single { it.key == cuisine }.blocked.orEmpty()
        assertTrue(blocked.contains(picked.name) && blocked.contains("规格"))
        assertEquals(setOf("name"), row.defaults)
        assertSame(book, book.resolveDishUpdate(row, setOf(cuisine)))
        assertEquals(picked, saved.applyPresetFields(picked, row.values, setOf(cuisine)).second)
        val editor = book.begin().writeDish(picked)
        assertNotNull(editor.presetOptions(next).single { it.key == cuisine }.problem)
        assertEquals(editor, editor.applyDishPreset(next, setOf(cuisine)))
        val updated = book.resolveDishUpdate(row, row.defaults).active!!.dishes.single()
        assertEquals("新肠粉", updated.name)
        assertEquals(picked.variants, updated.variants)
        assertEquals(500L, updated.priceFen)
    }

    @Test fun updateSkipsOnlyTheConflictingFieldOfADraftWithItsOwnVariants() {
        val picked = adopted(library(binding = null)).copy(tagIds = emptySet())
        val saved = menu.copy(facets = listOf(cuisineGroup.copy(single = true)), dishes = listOf(picked))
        val draft = picked.copy(variants = listOf(DishVariant("mine", setOf("lake:tag/cantonese"))))
        val book = FamilyLobby().save(saved).edit(EditBasket(saved, Combination()).writeDish(draft))
        val row = book.dishUpdates(library(name = "新肠粉", binding = "hunan")).single()
        val applied = book.resolveDishUpdate(row, row.defaults)
        assertEquals(setOf("lake:tag/hunan"), applied.active!!.dishes.single().tagIds)
        val editing = applied.latestDraft!!.inputDish()
        assertEquals("新肠粉", editing.name)
        assertTrue(editing.tagIds.isEmpty())
        assertEquals(draft.variants, editing.variants)
    }

    @Test fun onlyThePresetOwnerGetsChangesEvenAfterSwitchingAppearanceOrUsingAPhoto() {
        val original = library()
        val next = library(name = "鲜虾肠粉", binding = "hunan")
        val picked = adopted(original)
        val photo = picked.copy(id = "two", foodId = null, photo = "home.jpg", name = "自家粉")
        val skin = MenuDish("three", "自家饭", foodId = dishId, adoption = DishAdoption())
        val saved = FamilyLobby().save(menu.copy(dishes = listOf(skin, picked, photo)))
        val refreshed = saved.followPacks(next)
        assertEquals(listOf("自家饭", "虾仁肠粉", "自家粉"), refreshed.active!!.dishes.map { it.name })
        assertEquals(listOf("one", "two"), refreshed.dishUpdates(next).map { it.dish.id })
        val first = refreshed.dishUpdates(next).first()
        assertEquals(setOf("name", cuisine), first.defaults)
        assertEquals(setOf(cuisine), refreshed.dishUpdates(next).last().defaults)
        assertTrue(refreshed.hasDishUpdates(next))
        assertFalse(refreshed.copy(archive = setOf(menu.id)).hasDishUpdates(next))
        assertFalse(refreshed.hasDishUpdates(PackLibrary()))
    }

    @Test fun allChangedFieldsAreComparedByIdAndClearedOrPersonalFieldsStartUnchecked() {
        val original = library()
        val picked = adopted(original).copy(
            name = "早餐粉", flavors = emptySet(),
            adoption = DishAdoption(dishId, original.presetValues(dishId), setOf(flavor, method)),
        )
        val next = library("鲜虾肠粉", "主食",
            listOf("shiyun:tag/light", "shiyun:tag/fried", "shiyun:tag/meat"), binding = null)
        val row = FamilyLobby().save(menu.copy(dishes = listOf(picked))).dishUpdates(next).single()
        assertEquals(setOf("name", group, flavor, method, ingredient, cuisine), row.fields.map { it.key }.toSet())
        assertEquals(setOf(group, ingredient, cuisine), row.defaults)
        val taste = row.fields.single { it.key == flavor }
        assertEquals(setOf("shiyun:tag/savory"), taste.before)
        assertEquals(emptySet<String>(), taste.current)
        assertEquals(setOf("shiyun:tag/light"), taste.after)
        assertTrue(taste.personal)
        assertEquals(emptySet<String>(), row.fields.single { it.key == cuisine }.after)
    }

    @Test fun aDuplicateTitleCannotBeForcedButOtherChangesCanBeAppliedAndRejectedOnesDoNotReturn() {
        val original = library()
        val next = library(name = "ABC", binding = null)
        val picked = adopted(original)
        val other = MenuDish("other", "ａｂｃ")
        val saved = FamilyLobby().save(menu.copy(dishes = listOf(picked, other)))
        val row = saved.dishUpdates(next).single()
        assertNotNull(row.fields.single { it.key == "name" }.blocked)
        assertEquals(setOf(cuisine), row.defaults)
        assertSame(saved, saved.resolveDishUpdate(row, setOf("name")))

        val applied = saved.resolveDishUpdate(row, row.defaults)
        val dish = applied.active!!.dishes.first()
        assertEquals("虾仁肠粉", dish.name)
        assertEquals(otherId, dish.foodId)
        assertEquals(dishId, dish.adoption!!.source)
        assertTrue(dish.tagIds.isEmpty())
        assertEquals(other, applied.active!!.dishes.last())
        assertSame(applied, applied.resolveDishUpdate(row, emptySet()))
        val restart = MenuCodec.decode(MenuCodec.encode(applied))
        assertFalse(restart.hasDishUpdates(next))
        val newer = library(name = "改良肠粉", binding = null)
        assertEquals("name", restart.dishUpdates(newer).single().fields.single().key)
    }

    @Test fun acceptingChangesUpdatesUntouchedDraftFieldsWithoutOverwritingDraftEditsOrResurrectingRows() {
        val original = library()
        val next = library("鲜虾肠粉", "蒸点",
            listOf("shiyun:tag/light", "shiyun:tag/fried", "shiyun:tag/meat"), "hunan")
        val picked = adopted(original)
        val quick = Combination("赶车", mapOf("点心" to 1))
        val saved = menu.copy(dishes = listOf(picked), presets = listOf(quick))
        val edited = picked.copy(name = "家里的粉", flavors = emptySet())
        val extra = MenuDish("new", "新菜")
        val draft = EditBasket(saved.copy(dishes = listOf(edited, extra)), quick, writing = "写到一半")
        val before = FamilyLobby().save(saved).edit(draft)
        val row = before.dishUpdates(next).single()
        val result = before.resolveDishUpdate(row, row.defaults)
        val changed = result.active!!.dishes.single()
        assertEquals("鲜虾肠粉", changed.name)
        assertEquals(setOf("清淡"), changed.flavors)
        assertEquals(setOf("油炸"), changed.methods)
        assertEquals(setOf("肉类"), changed.ingredients)
        assertEquals(setOf("lake:tag/hunan"), changed.tagIds)
        assertEquals(otherId, changed.foodId)
        assertEquals(setOf(result.active!!.categories.single { it.name == "蒸点" }.id), changed.groups)
        val kept = result.latestDraft!!
        assertEquals("写到一半", kept.writing)
        assertEquals(quick, kept.plan)
        assertEquals(extra, kept.menu.dishes.last())
        val carried = kept.menu.dishes.first()
        assertEquals("家里的粉", carried.name)
        assertTrue(carried.flavors.isEmpty())
        assertEquals(changed.groups, carried.groups)
        assertEquals(changed.methods, carried.methods)
        assertEquals(changed.tagIds, carried.tagIds)
        assertFalse(result.save(kept.menu).hasDishUpdates(next))

        val removed = before.edit(draft.copy(menu = draft.menu.copy(dishes = listOf(extra))))
        assertEquals(removed.drafts, removed.resolveDishUpdate(row, row.defaults).drafts)
    }

    @Test fun pausedDishEditingKeepsTypedTextWhileApplyingOtherUpdatesToTheStoredInput() {
        val picked = adopted(library())
        val extra = MenuDish("other", "别的菜")
        val saved = menu.copy(dishes = listOf(picked, extra))
        val typing = EditBasket(saved, Combination()).writeDish(picked).copy(writing = "我的粉")
        val next = library(name = "新肠粉", binding = "hunan")
        for (paused in listOf(typing, typing.writeDish(extra))) {
            val lobby = FamilyLobby().save(saved).edit(paused)
            val row = lobby.dishUpdates(next).single()
            val updated = lobby.resolveDishUpdate(row, row.defaults)
            val draft = updated.latestDraft!!
            assertEquals(paused.writing, draft.writing)
            val resumed = if (draft.editingId == picked.id) draft else draft.clearInput()
            assertEquals("我的粉", resumed.writing)
            assertEquals(setOf("lake:tag/hunan"), resumed.inputDish().tagIds)
            assertFalse(updated.save(resumed.acceptDish()!!.menu).hasDishUpdates(next))
        }
    }

    @Test fun aBindingOnlyChangeIsShownInThePackComparisonForThePresetNotForBorrowedArt() {
        val original = library()
        val changed = library(binding = "hunan")
        val diff = PackComparison(original, original.packs.single(), changed.packs.single())
        val adopted = menu.copy(dishes = listOf(adopted(original)))
        val skin = menu.copy(id = "skin", dishes = listOf(
            MenuDish("skin", "自家饭", foodId = dishId, adoption = DishAdoption())))
        val book = FamilyLobby().save(skin).save(adopted)
        assertEquals(listOf(adopted.id), diff.affectedMenus(original, book).map { it.id })
    }
}
