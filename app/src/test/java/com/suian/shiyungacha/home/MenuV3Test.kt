package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

class MenuV3Test {
    @get:Rule val temp = TemporaryFolder()
    private val rice = "lake:food/rice"
    private val soup = "lake:food/soup"
    private val first = MenuDish("mine", "东街小碗饭", foodId = rice)
    private val second = first.copy(id = "other", name = "家里的焖饭")
    private val family = MealMenu("our-table", Meal.LUNCH, "午休", categoriesFor(Meal.LUNCH),
        listOf(first, second))
    private val photo = byteArrayOf(1, 2, 3)

    private fun send(menu: MealMenu, library: PackLibrary = PackLibrary()): File = temp.newFile().also {
        MenuArchive.write(it.outputStream(), menu, library) { photo }
    }

    private fun manifest(file: File) = ZipFile(file).use { zip ->
        JSONObject(zip.getInputStream(zip.getEntry("menu.json")).bufferedReader().use { it.readText() })
    }

    private fun receive(root: JSONObject): MealMenu {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            zip.putNextEntry(ZipEntry("menu.json"))
            zip.write(root.toString().encodeToByteArray())
        }
        return MenuArchive.read(file, emptyList()).menu
    }

    private fun pack(foodId: String, key: String): ResourcePack {
        val manifest = PackManifest("@lake/$key", key, "1.0.0", listOf("家人"), null, null, null, null, emptyMap())
        val food = PackFood(foodId, key, emptyList(), emptyList(), emptyList(), null)
        return ResourcePack(temp.newFile(), manifest, mapOf(food.directory + "food.json" to (1L to 0L)),
            mapOf(foodId to food), emptyMap(), emptyMap())
    }

    @Test fun sharingOneAppearanceKeepsBothRowsButDoesNotMakeV2AcceptDuplicateFoodIds() {
        val file = send(family)
        val raw = manifest(file)
        assertEquals(3, raw.getInt("version"))
        val imported = MenuArchive.read(file, emptyList()).menu
        assertEquals(listOf("东街小碗饭", "家里的焖饭"), imported.dishes.map { it.name })
        assertEquals(listOf(rice, rice), imported.dishes.map { it.foodId })
        assertEquals(4, (family.dishes + imported.dishes).map { it.id }.toSet().size)
        val refs = raw.getJSONArray("references")
        assertEquals(2, refs.length())
        refs.getJSONObject(0).put("item", "item-2")
        assertThrows(MenuFileError::class.java) { receive(raw) }
        raw.put("version", 2)
        for (i in 0 until refs.length()) refs.getJSONObject(i).remove("item")
        assertThrows(MenuFileError::class.java) { receive(raw) }
    }

    @Test fun appearancePresetAndPersonalNameRemainIndependentEvenOnAPhotoAcrossOfflineHops() {
        val look = pack(rice, "look")
        val preset = pack(soup, "preset")
        val both = PackLibrary(listOf(look, preset))
        val adoption = DishAdoption(soup, mapOf("name" to setOf("预设菜名")), setOf("name"))
        val mine = first.copy(adoption = adoption)
        val photoDish = MenuDish("private", "合照里的菜", photo = "family.jpg", adoption = adoption)
        val menu = family.copy(dishes = listOf(mine, second.copy(adoption = DishAdoption()), photoDish))
        val file = send(menu, both)
        assertFalse(manifest(file).toString().contains("family.jpg"))
        val one = MenuArchive.read(file, emptyList()).menu
        val saved = MenuCodec.menu(MenuCodec.menu(one))
        val (two, photos) = MenuArchive.read(send(saved), emptyList())
        assertArrayEquals(photo, photos.getValue("photos/1.jpg"))
        for (copy in listOf(one, two)) {
            assertEquals(menu.dishes.map { it.name }, copy.dishes.map { it.name })
            assertEquals(listOf(adoption, DishAdoption(), adoption), copy.dishes.map { it.adoption })
            assertNull(copy.dishes.last().foodId)
            assertEquals("photos/1.jpg", copy.dishes.last().photo)
            val none = copy.availability(PackLibrary())
            assertEquals("@lake/look", none.missing.single().pack!!.id)
            assertEquals(2, none.missingCount)
            assertEquals("@lake/preset", none.missingPresets.single().pack!!.id)
            assertEquals(listOf("东街小碗饭", "合照里的菜"), none.missingPresets.single().dishes.map { it.name })
            val withLook = copy.availability(PackLibrary(listOf(look)))
            assertFalse(withLook.ready)
            assertEquals(0, withLook.missingCount)
            assertEquals(2, withLook.missingPresetCount)
            assertTrue(copy.availability(both).ready)
        }
    }

    @Test fun changingAppearanceOfflinePreservesOnlyThePreviousPresetSource() {
        val library = PackLibrary(listOf(pack(rice, "from")))
        val dish = first.copy(adoption = DishAdoption(rice)).rememberSource(library)
        val changed = dish.copy(foodId = soup, reference = dish.presetReference())
        val file = send(family.copy(dishes = listOf(changed)))
        val menu = MenuArchive.read(file, emptyList()).menu
        val status = menu.availability(PackLibrary())
        assertNull(status.missing.single().pack)
        assertEquals("@lake/from", status.missingPresets.single().pack!!.id)
        val raw = manifest(file)
        raw.getJSONArray("references").getJSONObject(0).getJSONObject("preset").put("foodId", "lake:food/other")
        assertThrows(MenuFileError::class.java) { receive(raw) }
    }

    private val shops = DishFacet("store", "店铺",
        linkedMapOf("east" to "东街", "west" to "西街", "north" to "北街", "secret" to "私人地址"),
        single = true, draw = true)
    private val plan = Combination("一起送", linkedMapOf("row" to 2, "主食" to 1, "extra" to 1),
        whole = TagRule(any = setOf("east", "west"), none = setOf("north")),
        parts = mapOf("row" to TagRule(all = setOf("hot")), "extra" to TagRule()),
        sameFacet = "store")
    private val tagged = family.copy(
        dishes = listOf(first.copy(groups = setOf("主食"), tagIds = setOf("east", "late"),
            adoption = DishAdoption(rice, mapOf("old" to setOf("removed")), setOf("old")))),
        presets = listOf(plan), selected = plan.name,
        facets = listOf(
            DishFacet("menu.category", "类别", mapOf("other-meal" to "私人分类", "主食" to "主食"), draw = true),
            shops,
            DishFacet("temp", "温度", mapOf("hot" to "热食", "cold" to "冷食"), draw = true),
            DishFacet("time", "取餐时间", mapOf("late" to "晚取"), enabled = false),
            DishFacet("private", "私藏", mapOf("tea" to "奶茶店")),
        ))

    @Test fun onlySelectedAndRequiredLabelsTravelIncludingMissingCandidatesAndEmptyRows() {
        val file = send(tagged)
        val json = manifest(file)
        val text = json.toString()
        for (omit in listOf("私人地址", "secret", "冷食", "私藏", "奶茶店", "私人分类", "other-meal")) {
            assertFalse(omit, text.contains(omit))
        }
        assertEquals(3, json.getInt("version"))
        val copy = MenuArchive.read(file, emptyList()).menu
        assertEquals(tagged.dishes.single().tagIds, copy.dishes.single().tagIds)
        assertEquals(tagged.dishes.single().adoption, copy.dishes.single().adoption)
        assertEquals(listOf("menu.category", "store", "temp", "time"), copy.facets.map { it.id })
        assertEquals(shops.copy(tags = shops.tags - "secret"), copy.facets[1])
        assertEquals(mapOf("hot" to "热食"), copy.facets[2].tags)
        assertFalse(copy.facets.last().enabled)
        assertEquals(plan, copy.defaultCombination)
        assertEquals(listOf("row", "主食", "extra"), copy.defaultCombination.counts.keys.toList())
        assertTrue(copy.supports(plan))
        assertEquals("一起送（4 份 · 同一家店 · 整餐条件 · 每份条件）", copy.sharedPlanLabel(plan))
        val noDishes = tagged.copy(dishes = emptyList(),
            presets = listOf(Combination(plan.name, sameFacet = "store")))
        val empty = MenuArchive.read(send(noDishes), emptyList()).menu
        assertEquals("store", empty.defaultCombination.sameFacet)
        assertTrue(empty.facets.single { it.id == "store" }.tags.isEmpty())
        assertEquals("一起送（1 份 · 同一家店）", empty.sharedPlanLabel(empty.defaultCombination))
    }

    @Test fun externalDefinitionsReferencesAndBaselinesMustBeConsistentBeforePreview() {
        val valid = manifest(send(tagged)).toString()
        fun reject(reason: String, mutate: (JSONObject) -> Unit) {
            val root = JSONObject(valid)
            mutate(root.getJSONObject("menu"))
            assertThrows(reason, MenuFileError::class.java) { receive(root) }
        }
        fun JSONObject.facet(i: Int) = getJSONArray("facets").getJSONObject(i)
        fun JSONObject.dish() = getJSONArray("dishes").getJSONObject(0)
        fun JSONObject.plan() = getJSONArray("plans").getJSONObject(0)

        reject("额外标签没有定义") { it.dish().getJSONArray("tagIds").put("unknown") }
        reject("跨组重用标签 ID") {
            it.facet(3).getJSONObject("tags").put("east", "早取")
            it.facet(3).put("order", JSONArray(listOf("late", "east")))
        }
        reject("同一标签组的 ID 重复") { it.facet(3).put("id", "store") }
        reject("单选组不能选择两个值") { it.dish().getJSONArray("tagIds").put("west") }
        reject("不能混入无关的库标签") {
            it.facet(3).getJSONObject("tags").put("unrelated", "私藏")
            it.facet(3).put("order", JSONArray(listOf("late", "unrelated")))
        }
        reject("标签内容必须是单行") { it.facet(3).put("name", "错\n行") }
        reject("排序不能重复") { it.facet(1).getJSONArray("order").put(1, "east") }
        reject("标记必须是布尔值") { it.facet(1).put("draw", "true") }
        reject("已停用的同组条件") { it.facet(1).put("enabled", false) }
        reject("整餐条件指向未知标签") { it.plan().getJSONObject("whole").getJSONArray("all").put("x") }
        reject("一行条件找不到份数") { it.plan().getJSONObject("parts").apply { put("other", get("row")) } }
        reject("份数行 ID 无效") {
            val plan = it.plan()
            plan.getJSONObject("counts").apply { put(" ", remove("extra")) }
            plan.getJSONObject("parts").apply { put(" ", remove("extra")) }
            plan.getJSONArray("order").put(2, " ")
        }
        reject("预设基准名应当只有一个") {
            it.dish().getJSONObject("adoption").getJSONObject("baseline").put("name", JSONArray(listOf("甲", "乙")))
        }
        reject("自定义字段键无效") { it.dish().getJSONObject("adoption").getJSONArray("personal").put(" ") }
        reject("预设来源无效") { it.dish().getJSONObject("adoption").put("source", "not-food") }
    }

    @Test fun aMissingBuiltInTagCannotBeReinterpretedAsAStoreByAnImportedGroup() {
        val menu = family.copy(id = "menu",
            dishes = listOf(MenuDish("item-1", "糖水", flavors = setOf("清淡", "香甜"))),
            facets = listOf(
                DishFacet("shiyun:facet/flavor", "口味", mapOf("shiyun:tag/sweet" to "香甜")),
                shops.copy(tags = mapOf("shiyun:tag/light" to "东街")),
            ))
        val file = JSONObject().put("format", "shiyun-menu").put("version", 3)
            .put("menu", MenuCodec.menu(menu)).put("references", JSONArray())
        assertThrows(MenuFileError::class.java) { receive(file) }
    }

    @Test fun oldFormatsCannotCarryNewFieldsAndUnorderedV2PlansRemainReadable() {
        val classic = family.copy(dishes = emptyList(),
            presets = listOf(Combination("两份", linkedMapOf("饮品" to 1, "主食" to 1))))
        val old = manifest(send(classic)).put("version", 2)
        val data = old.getJSONObject("menu")
        data.getJSONArray("plans").getJSONObject(0).remove("order")
        assertEquals(classic.presets, receive(old).presets)
        data.getJSONArray("plans").getJSONObject(0).put("sameFacet", "menu.category")
        assertThrows(MenuFileError::class.java) { receive(old) }
        assertThrows(MenuFileError::class.java) {
            MenuArchive.write(ByteArrayOutputStream(), tagged, emptyList()) { photo }
        }
    }
}
