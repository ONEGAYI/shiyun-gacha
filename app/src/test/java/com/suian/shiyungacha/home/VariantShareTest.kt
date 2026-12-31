package com.suian.shiyungacha

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

class VariantShareTest {
    @get:Rule val temp = TemporaryFolder()
    private val labels = DishFacet("size", "份量", mapOf("l" to "大份", "s" to "小份"))
    private val dish = MenuDish("home", "东街牛肉面", variants = listOf(
        DishVariant("big", setOf("l"), appearance = VariantAppearance(photo = "own.jpg")),
        DishVariant("small", setOf("s"), appearance = VariantAppearance(photo = "small.jpg")),
    ), photo = "own.jpg", defaultVariantId = "small")
    private val menu = MealMenu("ours", Meal.LUNCH, "午休", categoriesFor(Meal.LUNCH),
        listOf(dish), facets = listOf(labels))

    @Test fun variantAndCommonPhotosTravelOnceAndInstallWithFreshNamesOnlyAfterCommit() {
        val file = temp.newFile()
        val reads = mutableListOf<String>()
        MenuArchive.write(file.outputStream(), menu, PackLibrary()) { reads.add(it); it.toByteArray() }
        assertEquals(listOf("own.jpg", "small.jpg"), reads)
        assertTrue(menu.exportSummary.contains("含 2 张照片"))
        val parcel = MenuArchive.read(file, emptyList())
        val input = parcel.menu.dishes.single()
        assertEquals(input.photo, input.variants.first().appearance!!.photo)
        assertEquals("photos/2.jpg", input.variants.last().appearance!!.photo)
        val folder = temp.newFolder()
        val old = File(folder, "keep.jpg").apply { writeText("旧菜单") }
        var installed: MealMenu? = null
        fun install(data: MenuParcel, accept: Boolean) = runBlocking {
            MenuFiles.installPhotos(folder, data, Dispatchers.Unconfined, { bytes, out -> out.write(bytes) }) {
                installed = it
                accept
            }
        }
        assertThrows(MenuFileError::class.java) { install(parcel.copy(photos = parcel.photos - "photos/2.jpg"), true) }
        assertNull(installed)
        assertFalse(install(parcel, false))
        assertEquals(listOf(old), folder.listFiles()!!.toList())
        assertTrue(install(parcel, true))
        val copy = installed!!.dishes.single()
        assertEquals(3, folder.list()!!.size)
        assertEquals(copy.photo, copy.variants.first().appearance!!.photo)
        assertEquals("own.jpg", DishPhoto.resolve(folder, copy.photo)!!.readText())
        assertEquals("small.jpg", DishPhoto.resolve(folder, copy.variants.last().appearance!!.photo)!!.readText())
        assertEquals(copy.variants.last().id, copy.defaultVariantId)
        assertEquals("旧菜单", old.readText())
    }

    private val food = "east:food/noodles"

    private fun library(key: String, size: Long): PackLibrary {
        val info = PackManifest("@east/$key", key, "1.0.0", listOf("家人"), null, null, null, null, emptyMap())
        val noodles = PackFood(food, dish.name, emptyList(), emptyList(), emptyList(), null)
        val files = mapOf(noodles.directory + "food.json" to (1L to 0L),
            noodles.directory + "preview.webp" to (size to 0xffffffffL))
        return PackLibrary(listOf(ResourcePack(temp.newFile(), info, files,
            mapOf(food to noodles), emptyMap(), emptyMap())))
    }

    private fun send(menu: MealMenu, shelf: PackLibrary): File = temp.newFile().also { file ->
        MenuArchive.write(file.outputStream(), menu, shelf) { error("没有照片") }
    }

    private val separate = menu.copy(dishes = listOf(dish.copy(photo = null, variants = listOf(
        dish.variants.first().copy(appearance = null),
        dish.variants.last().copy(appearance = VariantAppearance(foodId = food)),
    ))))

    @Test fun evenWhenTheDishItselfIsHandwrittenVariantArtRemembersTheLastRealPackAcrossOfflineHops() {
        val old = library("old", 9)
        val active = library("now", 11)
        val recorded = separate.followPacks(old).followPacks(active).followPacks(PackLibrary())
        val reopened = MenuCodec.decode(MenuCodec.encode(FamilyLobby().save(recorded))).active!!
        for ((source, shelf) in listOf(separate to active, reopened to PackLibrary())) {
            val copy = MenuArchive.read(send(source, shelf), emptyList()).menu
            val noodles = copy.dishes.single()
            assertNull(noodles.reference)
            val face = noodles.variants.last().appearance!!
            assertEquals(food, face.foodId)
            assertEquals("@east/now", face.reference!!.source!!.id)
            assertEquals(11L to 0xffffffffL, face.reference!!.appearance.getValue("preview.webp").entry)
            val missing = copy.availability(PackLibrary())
            assertEquals(1, missing.missingCount)
            assertEquals("@east/now", missing.missing.single().pack!!.id)
            assertEquals("东街牛肉面 · 小份", missing.missing.single().items.single().title)
            assertEquals(1, copy.availability(library("now", 12)).differentCount)
            assertTrue(copy.availability(active).ready)
        }
    }

    @Test fun eachReferenceBelongsToItsOwnItemAndVariantAndNeverCarriesAPreset() {
        val file = send(separate, library("now", 9))
        val text = ZipFile(file).use { zip ->
            zip.getInputStream(zip.getEntry("menu.json")).bufferedReader().use { it.readText() }
        }
        fun reject(change: (JSONObject) -> Unit) {
            val data = JSONObject(text)
            change(data.getJSONArray("references").getJSONObject(0))
            val broken = temp.newFile()
            ZipOutputStream(broken.outputStream()).use { zip ->
                zip.putNextEntry(ZipEntry("menu.json"))
                zip.write(data.toString().encodeToByteArray())
            }
            assertThrows(MenuFileError::class.java) { MenuArchive.read(broken, emptyList()) }
        }
        reject { it.put("item", "item-2") }
        reject { it.put("variant", "item-1-v1") }
        reject { it.put("foodId", "east:food/rice") }
        reject { it.put("preset", JSONObject().put("foodId", food)) }
        reject { it.getJSONObject("source").put("homepage", "file:///private") }
    }
}
