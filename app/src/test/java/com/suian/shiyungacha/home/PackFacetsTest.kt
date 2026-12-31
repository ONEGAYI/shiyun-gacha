package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackFacetsTest {
    @get:Rule val temp = TemporaryFolder()

    private val facet = "assets/china/facet/cuisine.json"
    private val tag = "assets/china/tag/cantonese.json"
    private val links = "assets/china/bindings/dim_sum.json"
    private val cuisine = """{"name":"菜系"}"""
    private val cantonese = """{"name":"粤菜","facet":"china:facet/cuisine"}"""
    private val shrimp = """{"china:tag/cantonese":["shiyun:food/har_gow"]}"""

    private fun pack(name: String, vararg files: Pair<String, String>, deps: String = "{}"): ResourcePack {
        val zip = temp.newFile()
        ZipOutputStream(zip.outputStream()).use { out ->
            fun put(path: String, data: String) {
                out.putNextEntry(ZipEntry(path))
                out.write(data.encodeToByteArray())
                out.closeEntry()
            }
            put("manifest.json", """{"format":1,"name":"$name","id":"@tea/$name","version":"1.0.0",
                "authors":["甲"],"dependencies":$deps}""")
            for ((path, data) in files) put(path, data)
        }
        return PackArchive.read(zip)
    }

    @Test fun deletingAGroupOrTagImportedBeforeItsFirstPackIsHonoredOnInstall() {
        val group = DishFacet("china:facet/cuisine", "菜系", mapOf("china:tag/cantonese" to "粤菜"))
        val empty = FamilyLobby().registerDefinitions(PackLibrary())
        val menu = empty.begin().menu.copy(facets = listOf(group), categories = emptyList(),
            dishes = listOf(MenuDish("d", "肠粉", tagIds = group.tags.keys)))
        val book = MealPath(empty).importCopy(menu)!!.lobby
        val pack = PackLibrary(listOf(pack("ext", facet to cuisine, tag to cantonese)))
        fun reopen(b: FamilyLobby) = MenuCodec.decode(MenuCodec.encode(b)).registerDefinitions(pack)
        val removed = TagCatalog(book).remove(group.id)!!
        assertFalse(reopen(removed).tagLibrary.any { it.id == group.id })
        val noTag = TagCatalog(book).remove(group.id, group.tags.keys.single())!!
        assertTrue(reopen(noTag).tagLibrary.single { it.id == group.id }.tags.isEmpty())
    }

    @Test fun standaloneTagPackIsAcceptedWithoutRegisteringAnyFood() {
        val extension = pack("tags", "assets/china/tag/" to "", facet to cuisine, tag to cantonese, links to shrimp)
        assertTrue(extension.foods.isEmpty())
        assertEquals(shrimp, PackLibrary(listOf(extension)).bytes(links)!!.decodeToString())
        assertEquals(PackFacet("china:facet/cuisine", "菜系"), extension.labelFiles[facet])
        assertEquals(PackTag("china:tag/cantonese", "粤菜", "china:facet/cuisine"), extension.labelFiles[tag])
        assertEquals(mapOf("china:tag/cantonese" to setOf("shiyun:food/har_gow")),
            (extension.labelFiles[links] as PackBindings).links)
    }

    @Test fun malformedReferencesAreErrorsWithPathsNotDanglingLinks() {
        for ((path, data) in listOf(
            facet to """{"name":" "}""", facet to """{"name":"菜系","counts":1}""",
            tag to """{"name":"粤菜"}""", tag to cantonese.replace(":facet/", ":tag/"),
            links to shrimp.replace("china:tag/", ""), links to shrimp.replace(":food/", ":tag/"),
            links to """{"china:tag/cantonese":"shiyun:food/har_gow"}""",
            links to """{"china:tag/cantonese":[],"china:tag/cantonese":[]}""",
            "assets/china/tag/NotValid.json" to cantonese,
        )) {
            val error = assertThrows(PackError::class.java) { pack("bad", path to data) }
            assertTrue(error.message!!.contains(path))
        }
    }

    private val roll = "house:food/roll"
    private val tea = "house:food/tea"
    private val rollPath = "assets/house/food/roll/food.json"
    private val teaPath = "assets/house/food/tea/food.json"
    private val sweet = """{"name":"肠粉","tags":["china:tag/cantonese"]}"""
    private val plain = """{"name":"茶"}"""

    @Test fun fileWinnersAreSelectedBeforeMergingPairsWithWinningFoodTags() {
        val base = pack("lower", facet to cuisine, tag to cantonese, rollPath to sweet, teaPath to plain,
            links to """{"china:tag/cantonese":["$tea"]}""")
        val top = pack("upper", facet to """{"name":"风味"}""", tag to """{"name":"广府","facet":"china:facet/cuisine"}""",
            links to """{"china:tag/cantonese":["$roll","$roll","new:food/absent"]}""")
        val extra = pack("extra", "assets/home/bindings/custom.json" to
            """{"china:tag/cantonese":["$roll"],"new:tag/absent":["$tea"]}""")
        val library = PackLibrary(listOf(top, extra, base))
        val snapshot = PackTagSnapshot("china:tag/cantonese", "广府", "china:facet/cuisine", "风味")
        assertEquals(listOf(snapshot), library.labels.tagsFor(roll))
        assertTrue(library.labels.tagsFor(tea).isEmpty())
        assertTrue(library.labels.tagsFor(null).isEmpty())
        assertTrue(library.labels.waiting(links)!!.contains("new:food/absent"))
        assertEquals(top, library.provider(links))
        val other = library.arranged(library.order.place("@tea/lower", 0))
        assertEquals("菜系", other.labels.tagsFor(tea).single().facetName)
        assertEquals("粤菜", other.labels.tagsFor(roll).single().name)
        assertNull(other.labels.waiting(links))
        val replace = pack("roll", rollPath to """{"name":"上层肠粉"}""")
        assertTrue(PackLibrary(listOf(replace, base)).labels.tagsFor(roll).isEmpty())
    }

    @Test fun absentOrOutdatedProvidersHoldOnlyAffectedLinksAndCanReturnOffline() {
        val main = pack("main", facet to cuisine, tag to cantonese, teaPath to plain,
            links to """{"china:tag/cantonese":["$roll","$tea"]}""", deps = """{"@tea/old":"1.1.0"}""")
        val store = PackStore(temp.newFolder())
        fun install(pack: ResourcePack) =
            pack.file.inputStream().use { input -> store.preview(input).use { store.install(it) } }
        val alone = install(main)
        assertEquals("粤菜", alone.labels.tagsFor(tea).single().name)
        assertTrue(alone.labels.tagsFor(roll).isEmpty())
        val low = install(pack("old", rollPath to """{"name":"旧肠粉"}"""))
        assertTrue(low.labels.tagsFor(roll).isEmpty())
        assertTrue(low.labels.waiting(links)!!.contains("@tea/old"))
        val high = install(pack("new", rollPath to sweet))
        assertEquals(1, high.labels.tagsFor(roll).size)
        val disabled = store.apply(high, high.order.place("@tea/main", null))
        assertTrue(disabled.labels.tagsFor(roll).isEmpty())
        assertTrue(disabled.labels.waiting(rollPath)!!.contains("china:tag/cantonese"))
        val restored = store.apply(disabled, disabled.order.place("@tea/main", 0))
        assertEquals(high.labels.tagsFor(roll), restored.labels.tagsFor(roll))
        assertEquals(restored.labels.tagsFor(roll), PackStore(restored.packs.first().file.parentFile!!).open().labels.tagsFor(roll))
    }

    private fun common() = pack("common",
        "assets/shiyun/facet/flavor.json" to """{"name":"口味"}""",
        "assets/shiyun/tag/savory.json" to """{"name":"鲜香","facet":"shiyun:facet/flavor"}""",
        "assets/shiyun/facet/method.json" to """{"name":"做法"}""",
        "assets/shiyun/tag/steamed.json" to """{"name":"蒸制","facet":"shiyun:facet/method"}""",
        "assets/shiyun/facet/ingredient.json" to """{"name":"食材"}""",
        "assets/shiyun/tag/seafood.json" to """{"name":"水产","facet":"shiyun:facet/ingredient"}""",
        "assets/south/tag/savory.json" to """{"name":"鲜香","facet":"shiyun:facet/flavor"}""",
        rollPath to """{"name":"肠粉","tags":["shiyun:tag/savory","shiyun:tag/steamed","shiyun:tag/seafood"]}""",
        teaPath to """{"name":"茶","tags":["south:tag/savory"]}""")

    @Test fun quickPicksAdoptFixedAndExtensionTagsWithoutChangingExistingDishes() {
        val ext = pack("tags", facet to cuisine, tag to cantonese, links to """{"china:tag/cantonese":["$roll"]}""")
        val library = PackLibrary(listOf(ext, common()))
        for (meal in Meal.entries) {
            val menu = FamilyLobby(meal = meal).begin().menu
            val stock = menu.stock(emptyList(), library = library)
            val item = stock.single { it.foodId == roll }
            val adoption = requireNotNull(item.adoption)
            assertEquals(roll, adoption.source)
            assertEquals(setOf("肠粉"), adoption.baseline["name"])
            assertEquals(setOf("shiyun:tag/savory"), adoption.baseline[PickerAxis.FLAVOR.id])
            assertEquals(setOf("china:tag/cantonese"), adoption.baseline["china:facet/cuisine"])
            assertTrue(adoption.personal.isEmpty())
            assertEquals(setOf("咸鲜"), item.flavors)
            assertEquals(setOf("蒸制"), item.methods)
            assertEquals(setOf("水产"), item.ingredients)
            assertEquals(setOf("china:tag/cantonese"), item.tagIds)
            val drink = stock.single { it.foodId == tea }
            assertTrue(drink.flavors.isEmpty())
            assertEquals(setOf("south:tag/savory"), drink.tagIds)
            assertTrue(menu.dishes.isEmpty())
            val mine = item.copy(name = "自家肠粉", flavors = emptySet(), methods = setOf("水煮"), tagIds = emptySet())
            for (rows in listOf(menu.copy(dishes = listOf(mine)).stock(library = library), menu.stock(listOf(mine), library))) {
                assertEquals(mine, rows.single { it.id == mine.id })
                assertEquals("肠粉", rows.single { it.foodId == roll && it.id != mine.id }.name)
            }
        }
    }

    @Test fun sameNamesStaySeparateIntersectionCountsExcludeOnlyCurrentAxisAndNeverEditTheBasket() {
        val ext = pack("tags", facet to cuisine, tag to cantonese,
            "assets/other/facet/cuisine.json" to cuisine,
            "assets/other/tag/cantonese.json" to cantonese,
            "assets/other/tag/tea.json" to """{"name":"茶楼","facet":"other:facet/cuisine"}""",
            links to """{"china:tag/cantonese":["$roll","$roll"],"other:tag/cantonese":["$tea"],
                "other:tag/tea":["$roll","$tea"]}""")
        val library = PackLibrary(listOf(ext, common()))
        val home = FamilyLobby().begin().menu
        val hand = MenuDish("hand", "肠粉", flavors = setOf("咸鲜"), groups = setOf("点心"))
        val plan = Combination("早茶", mapOf("点心" to 1))
        val menu = home.copy(dishes = listOf(hand), selected = plan.name, presets = listOf(plan))
        val stock = menu.stock(emptyList(), library = library)
        val tabs = PickerColumns(stock, menu.categories, library.labels)
        assertEquals(6, tabs.all.size)
        assertEquals(6, tabs.all.values.map { it.label }.distinct().size)
        val id = "china:facet/cuisine"
        val flavor = "shiyun:facet/flavor"
        val one = "china:tag/cantonese"
        val two = "other:tag/cantonese"
        assertNotEquals(tabs.all.getValue(id).choices.getValue(one), tabs.all.getValue(id).choices.getValue(two))
        val taste = tabs.all.getValue(flavor).choices
        assertNotEquals(taste.getValue("shiyun:tag/savory"), taste.getValue("south:tag/savory"))
        val both = mapOf(id to one, "other:facet/cuisine" to "other:tag/tea")
        val cuisine = tabs.shelf(id, both)
        assertEquals(listOf(roll), cuisine.shown.map { it.foodId })
        assertEquals(2, cuisine.count(null))
        assertEquals(1, cuisine.count(one))
        assertEquals(1, cuisine.count(two))
        assertEquals(0, tabs.shelf(flavor, both).count("south:tag/savory"))
        val savory = mapOf(flavor to "shiyun:tag/savory")
        assertEquals(setOf(roll, null), tabs.shelf(flavor, savory).shown.map { it.foodId }.toSet())
        assertEquals(0, tabs.shelf(id, savory).count(two))
        assertEquals(3, tabs.shelf(id, emptyMap()).shown.size)
        assertEquals(listOf(hand), menu.dishes)
        assertEquals(listOf(plan), menu.presets)
    }

    @Test fun quickPickRespectsDeletedTagsAndSingleChoiceWithoutLosingThePackageBaseline() {
        val ext = pack("tags", facet to cuisine, tag to cantonese,
            "assets/china/tag/north.json" to """{"name":"北方","facet":"china:facet/cuisine"}""",
            links to """{"china:tag/cantonese":["$roll"],"china:tag/north":["$roll"]}""")
        val library = PackLibrary(listOf(ext, common()))
        val region = DishFacet("china:facet/cuisine", "口味来源",
            mapOf("china:tag/cantonese" to "广东", "china:tag/north" to "北方"), single = true)
        val menu = FamilyLobby().begin().menu.copy(facets = listOf(
            DishFacet(PickerAxis.FLAVOR.id, "味道", emptyMap()), region))
        val quick = menu.stock(library = library).single { it.foodId == roll }
        assertTrue(quick.flavors.isEmpty())
        assertTrue(quick.tagIds.isEmpty())
        assertEquals(setOf("蒸制"), quick.methods)
        assertEquals(region.tags.keys, quick.adoption!!.baseline[region.id])
    }

    @Test fun aPackageCannotRenameTheSavedFlavorOfAPersonalDishInALegacyMenu() {
        val library = PackLibrary(listOf(common()))
        val mine = MenuDish("mine", "自家肠粉", flavors = setOf("咸鲜"), foodId = roll)
        val menu = FamilyLobby().begin().menu.copy(dishes = listOf(mine))
        val tabs = PickerColumns(menu.stock(library = library), menu.categories, library.labels, foods = library.foods)
        fun search(query: String) = tabs.shelf(PickerAxis.GROUP.id, emptyMap(), query).shown
        assertEquals(listOf(mine), search("自家 咸鲜"))
        assertTrue(search("自家 鲜香").isEmpty())
        assertEquals(setOf("肠粉", "茶"), search("鲜香").map { it.name }.toSet())
    }

    @Test fun localLayoutRestoresByIdEvenWhenOffAndInvalidFiltersCannotTrapTheUser() {
        val extension = pack("tags", facet to cuisine, tag to cantonese, links to
            """{"china:tag/cantonese":["$roll"]}""")
        val main = common()
        val menu = FamilyLobby().begin().menu
        fun columns(vararg packs: ResourcePack, prefs: PickerLayout = PickerLayout()): PickerColumns {
            val library = PackLibrary(packs.toList())
            return PickerColumns(menu.stock(emptyList(), library = library), menu.categories, library.labels, prefs)
        }
        val id = "china:facet/cuisine"
        val method = PickerAxis.METHOD.id
        val all = columns(extension, main)
        val moved = all.layout.move(id, -1, all.all.keys).toggle(method)
        val stored = PickerLayout.decode(moved.encode())
        val restored = columns(main, extension, prefs = stored)
        assertEquals(listOf(PickerAxis.GROUP.id, PickerAxis.FLAVOR.id, id, PickerAxis.INGREDIENT.id),
            restored.visible.keys.toList())
        val filters = mapOf(id to "china:tag/cantonese", method to "shiyun:tag/steamed")
        assertEquals(filters - method, restored.valid(filters))
        assertTrue(columns(extension).valid(filters).isEmpty())
        val off = columns(main, prefs = stored)
        assertFalse(id in off.visible)
        assertTrue(off.valid(filters).isEmpty())
        val back = columns(extension, main, prefs = off.layout)
        assertEquals(restored.visible.keys.toList(), back.visible.keys.toList())
        val hidden = columns(main, extension, prefs = stored.toggle(id))
        assertTrue(hidden.valid(filters).isEmpty())
        assertEquals(2, hidden.shelf(id, filters).shown.size)
        val onlyExtra = PickerLayout(all.all.keys.toList(), PickerAxis.entries.map { it.id }.toSet())
        assertEquals(setOf(PickerAxis.GROUP.id), columns(main, prefs = onlyExtra).visible.keys)
    }

    @Test fun pickerCaptionPrefersDishDetailsUnlessTheSourceDistinguishesRows() {
        val library = PackLibrary(listOf(pack("house", rollPath to sweet, teaPath to plain)))
        val dish = MenuDish("a", "肠粉", flavors = setOf("咸鲜"), methods = setOf("蒸制"), foodId = roll)
        val other = MenuDish("b", "茶", foodId = tea)
        val columns = PickerColumns(listOf(dish, other), emptyList(), library.labels)
        val group = columns.active(PickerAxis.GROUP.id)
        assertEquals("咸鲜 · 蒸制", library.pickerCaption(dish, false, columns, group, emptyMap()))
        assertEquals("house · house:food/roll", library.pickerCaption(dish, true, columns, group, emptyMap()))
        assertEquals("缺少餐品", PackLibrary().pickerCaption(dish, false, columns, group, emptyMap()))
        assertEquals("house", library.pickerCaption(other, false, columns, group, emptyMap()))
        val sign = MenuDish("pen", "茶")
        assertEquals("照片", library.pickerCaption(sign.copy(photo = "tea.jpg"), true, columns, group, emptyMap()))
        assertEquals("菜名签", library.pickerCaption(sign, true, columns, group, emptyMap()))
    }

    @Test fun pickerCaptionUsesActiveLabelAndOmitsMissingCategoryOrTag() {
        val library = PackLibrary(listOf(pack("south", rollPath to sweet, teaPath to plain,
            facet to cuisine, tag to cantonese)))
        val menu = FamilyLobby().begin().menu
        val stock = menu.stock(emptyList(), library = library)
        val columns = PickerColumns(stock, menu.categories, library.labels)
        val tab = columns.active("china:facet/cuisine")
        val dish = stock.single { it.foodId == roll }
        assertEquals("粤菜", library.pickerCaption(dish, false, columns, tab, mapOf(tab.id to "china:tag/cantonese")))
        assertEquals("south", library.pickerCaption(stock.single { it.foodId == tea }, false, columns, tab, emptyMap()))
        assertEquals("水煮", library.pickerCaption(dish.copy(methods = setOf("水煮")), false, columns,
            columns.active(PickerAxis.INGREDIENT.id), emptyMap()))
    }
}
