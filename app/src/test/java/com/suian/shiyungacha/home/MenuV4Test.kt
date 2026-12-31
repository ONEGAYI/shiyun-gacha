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

class MenuV4Test {
    @get:Rule val temp = TemporaryFolder()
    private val temperature = DishFacet("temperature", "温度",
        linkedMapOf("cold" to "冰", "hot" to "热", "warm" to "温", "other" to "不外传"), single = true)
    private val milk = MenuDish("private-dish", "豆浆", groups = setOf("饮品"), priceFen = 305L,
        variants = listOf(
            DishVariant("private-cold", setOf("cold")),
            DishVariant("private-hot", setOf("hot"), 0L, VariantAppearance(photo = "my-photo.jpg")),
            DishVariant("private-warm", setOf("warm"), 199L, VariantAppearance()),
        ), defaultVariantId = "private-hot")
    private val plan = Combination("赶车", mapOf("饮品" to 1), budgetFen = 500L)
    private val breakfast = MealMenu("private-menu", Meal.BREAKFAST, "早餐", categoriesFor(Meal.BREAKFAST),
        listOf(milk), listOf(plan), plan.name, listOf(temperature))
    private val picture = byteArrayOf(1, 2, 3)

    private fun send(menu: MealMenu, library: PackLibrary = PackLibrary()) = temp.newFile().also { file ->
        MenuArchive.write(file.outputStream(), menu, library) { picture }
    }

    private fun manifest(file: File) = ZipFile(file).use { zip ->
        zip.getInputStream(zip.getEntry("menu.json")).bufferedReader().use { JSONObject(it.readText()) }
    }

    private fun receive(json: String): MealMenu {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            zip.putNextEntry(ZipEntry("menu.json"))
            zip.write(json.encodeToByteArray())
        }
        return MenuArchive.read(file, emptyList()).menu
    }

    @Test fun defaultExportKeepsTheBudgetVariantsAndFacesWithoutPricesOrPrivateIds() {
        val file = send(breakfast)
        val raw = manifest(file)
        assertEquals(4, raw.getInt("version"))
        for (hidden in listOf("priceFen", "private-", "my-photo.jpg", "不外传")) {
            assertFalse(hidden, raw.toString().contains(hidden))
        }
        val ids = mutableSetOf<String>()
        repeat(2) {
            val (menu, photos) = MenuArchive.read(file, emptyList())
            val dish = menu.dishes.single()
            assertTrue(ids.add(menu.id))
            assertTrue(ids.add(dish.id))
            assertEquals(3, dish.variants.size)
            for (variant in dish.variants) assertTrue(ids.add(variant.id))
            assertEquals(dish.variants[1].id, dish.defaultVariantId)
            assertEquals(listOf(setOf("cold"), setOf("hot"), setOf("warm")), dish.variants.map { it.tagIds })
            assertEquals(temperature.tags - "other", menu.facets.single().tags)
            assertNull(dish.priceFen)
            assertTrue(dish.variants.all { it.priceFen == null })
            assertEquals(plan, menu.defaultCombination)
            assertNull(dish.variants.first().appearance)
            assertEquals(VariantAppearance(), dish.variants.last().appearance)
            assertEquals("photos/1.jpg", dish.variants[1].appearance!!.photo)
            assertArrayEquals(picture, photos.getValue("photos/1.jpg"))
        }
        assertEquals(305L, milk.priceFen)
        assertEquals("private-hot", milk.defaultVariantId)
    }

    @Test fun onlyAnExplicitOptInCarriesUnitAndOverridePricesIncludingZeroAndLongValues() {
        val tea = MenuDish("mine", "茶", priceFen = 0L)
        val menu = breakfast.copy(dishes = listOf(milk.copy(priceFen = Long.MAX_VALUE), tea),
            presets = listOf(plan.copy(budgetFen = 0L), Combination("不限"), Combination("聚餐", budgetFen = 4_294_967_297L)))
        val file = temp.newFile()
        MenuArchive.write(file.outputStream(), menu, PackLibrary(), includePrices = true) { picture }
        val received = MenuArchive.read(file, emptyList()).menu
        val (drink, free) = received.dishes
        assertEquals(Long.MAX_VALUE, drink.priceFen)
        assertEquals(listOf(null, 0L, 199L), drink.variants.map { it.priceFen })
        assertEquals(0L, free.priceFen)
        assertEquals(listOf(0L, null, 4_294_967_297L), received.presets.map { it.budgetFen })
        assertTrue(received.sharedPlanLabel(received.defaultCombination).contains("预算 ¥0"))
        assertFalse(manifest(send(received)).toString().contains("priceFen"))
        // 资源包与本菜单共用严格 JSON 读端；不能为了分的精度扩大其他数字的范围。
        assertThrows(IllegalArgumentException::class.java) {
            ArchiveJson("""{"format":4294967297}""".encodeToByteArray(), 128, 512).read()
        }
    }

    @Test fun simpleMenusKeepTheirFormatUnlessTheFileActuallyContainsANewField() {
        val simple = breakfast.copy(facets = emptyList(), dishes = listOf(MenuDish("tea", "茶", priceFen = 99L)))
        val limited = manifest(send(simple))
        assertEquals(4, limited.getInt("version"))
        assertEquals(500L, receive(limited.toString()).defaultCombination.budgetFen)
        val noLimit = simple.copy(presets = listOf(plan.copy(budgetFen = null)))
        val old = manifest(send(noLimit))
        assertEquals(2, old.getInt("version"))
        val copy = receive(old.toString())
        assertNull(copy.defaultCombination.budgetFen)
        assertNull(copy.dishes.single().priceFen)
        assertTrue(copy.dishes.single().variants.isEmpty())
        assertThrows(MenuFileError::class.java) {
            MenuArchive.write(ByteArrayOutputStream(), simple, emptyList()) { picture }
        }
        for (version in 2..3) {
            assertThrows(MenuFileError::class.java) { receive(limited.put("version", version).toString()) }
            old.getJSONObject("menu").getJSONArray("dishes").getJSONObject(0).put("priceFen", 0)
            assertThrows(MenuFileError::class.java) { receive(old.put("version", version).toString()) }
        }
    }

    @Test fun localTagIdsAndConditionsChangeTogetherAndEachRealRowObeysTheReceivingDevice() {
        val shop = DishFacet("shop", "店铺", mapOf("east" to "东街", "west" to "西街"), draw = true)
        val lunch = plan.copy(whole = TagRule(all = setOf("east")), sameFacet = "shop")
        val drink = milk.copy(variants = listOf(DishVariant("a", setOf("east")), DishVariant("b", setOf("west"))),
            defaultVariantId = "a")
        val menu = breakfast.copy(facets = listOf(shop), presets = listOf(lunch), dishes = listOf(drink))
        val imported = MenuArchive.read(send(menu), emptyList()).menu
        val conflict = DishFacet("shop", "取餐时间", mapOf("east" to "中午"))
        val path = MealPath(FamilyLobby(tagLibrary = defaultGroups + conflict))
        val preview = path.previewImport(imported)
        val book = path.importCopy(preview)!!.lobby
        val saved = MenuCodec.decode(MenuCodec.encode(book)).active!!
        val importedShop = saved.facets.single { it.name == "店铺" }
        assertNotEquals("shop", importedShop.id)
        val key = importedShop.tags.entries.single { it.value == "东街" }.key
        assertNotEquals("east", key)
        assertEquals(importedShop.id, saved.defaultCombination.sameFacet)
        assertEquals(setOf(key), saved.defaultCombination.whole.all)
        assertEquals(setOf(key), saved.dishes.single().variants.first().tagIds)
        assertEquals("中午", book.tagLibrary.single { it.id == "shop" }.tags["east"])

        val strict = MealPath(FamilyLobby(tagLibrary = defaultGroups + shop.copy(single = true)))
        assertNotNull(strict.importCopy(strict.previewImport(imported)))
        val mixed = menu.copy(dishes = listOf(drink.copy(tagIds = setOf("west"))))
        val invalidHere = MenuArchive.read(send(mixed), emptyList()).menu
        val error = assertThrows(MenuFileError::class.java) { strict.previewImport(invalidHere) }
        for (word in listOf("豆浆", "店铺", "单选")) assertTrue(word, error.message!!.contains(word))
        assertNull(strict.importCopy(invalidHere))
    }

    @Test fun evenImplicitBuiltInVariantTagsTravelWhenTheReceiverHasDeletedTheDefaults() {
        val sweet = "shiyun:tag/sweet"
        val implicit = milk.copy(variants = listOf(DishVariant("plain", setOf(sweet))), defaultVariantId = null)
        val file = send(breakfast.copy(facets = emptyList(), dishes = listOf(implicit)))
        val incoming = MenuArchive.read(file, emptyList()).menu
        assertEquals(mapOf(sweet to "香甜"), incoming.facets.single().tags)
        val home = FamilyLobby().registerDefinitions(PackLibrary())
        val path = MealPath(home.copy(tagLibrary = home.tagLibrary.filterNot { it.id == PickerAxis.FLAVOR.id }))
        val copy = path.importCopy(path.previewImport(incoming))!!.lobby.active!!
        assertEquals("香甜", copy.optionsFor(copy.dishes.single()).single().label)
        assertEquals(mapOf(sweet to "香甜"), copy.facets.single { it.id == PickerAxis.FLAVOR.id }.tags)
    }

    @Test fun malformedRowsReferencesAndAmountsAreRejectedBeforePreview() {
        val tea = milk.copy(variants = milk.variants.map { it.copy(appearance = null) })
        val json = manifest(send(breakfast.copy(dishes = listOf(tea)))).toString()
        fun reject(why: String, mutate: (JSONObject) -> Unit) {
            val root = JSONObject(json)
            mutate(root.getJSONObject("menu"))
            assertThrows(why, MenuFileError::class.java) { receive(root.toString()) }
        }
        fun JSONObject.dish() = getJSONArray("dishes").getJSONObject(0)
        fun JSONObject.row(i: Int = 0) = dish().getJSONArray("variants").getJSONObject(i)
        reject("默认行不存在") { it.dish().put("defaultVariantId", "other") }
        reject("编号重复") { it.row().put("id", it.row(1).get("id")) }
        reject("本机编号") { it.row().put("id", "not-an-archive-id") }
        reject("空规格") { it.row().put("tagIds", JSONArray()) }
        reject("未知标签") { it.row().getJSONArray("tagIds").put("unknown") }
        reject("重复标签") { it.row().getJSONArray("tagIds").put("cold") }
        reject("重复组合") { it.row().put("tagIds", it.row(1).get("tagIds")) }
        reject("单选冲突") { it.dish().put("tagIds", JSONArray(listOf("hot"))) }
        reject("两种签面") { it.row().put("appearance", JSONObject().put("foodId", "lake:food/tea").put("photo", "x")) }
        reject("缺少附件") { it.row().put("appearance", JSONObject().put("photo", "photos/1.jpg")) }
        reject("缺少来源") { it.row().put("appearance", JSONObject().put("foodId", "lake:food/tea")) }
        reject("字符串金额") { it.row().put("priceFen", "0") }
        reject("负数") { it.dish().put("priceFen", -1) }
        reject("分不能带小数") { it.row().put("priceFen", 1.5) }
        reject("不收实付") { it.dish().put("actualFen", 1) }
        for (bad in listOf("9223372036854775808", "0.1", "1e3", "01", "-1")) {
            val text = json.replace("\"budgetFen\":500", "\"budgetFen\":$bad")
            assertNotEquals(json, text)
            assertThrows(bad, MenuFileError::class.java) { receive(text) }
        }
    }
}
