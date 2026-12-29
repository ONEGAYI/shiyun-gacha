package com.suian.shiyungacha

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

class MenuV2Test {
    @get:Rule val temp = TemporaryFolder()
    private val v2 = """{"format":"shiyun-menu","version":2,
        "menu":{"id":"menu","name":"小桌","meal":"DINNER","categories":[{"id":"a","name":"主食"}],
        "dishes":[
        {"id":"item-1","name":"自家卤饭","foodId":"lake:food/rice","categories":["a"],"flavors":["咸鲜"],"methods":[],"ingredients":[]},
        {"id":"item-2","name":"自家卤饭","categories":[],"flavors":[],"methods":[],"ingredients":[],"photo":"photos/1.jpg"}],
        "plans":[{"name":"赶车","counts":{"a":1}}],"selected":"赶车"},
        "references":[{"foodId":"lake:food/rice","appearance":{},"tags":[]}]}"""
    private val jpg = byteArrayOf(1, 2, 3)

    private fun zip(json: String, photo: String? = "photos/1.jpg"): File = temp.newFile().also { file ->
        ZipOutputStream(file.outputStream()).use { zip ->
            zip.putNextEntry(ZipEntry("menu.json"))
            zip.write(json.encodeToByteArray())
            if (photo != null) {
                zip.putNextEntry(ZipEntry(photo))
                zip.write(jpg)
            }
        }
    }

    @Test fun aReferenceWithoutALocalModelIsNotHandwritingAndEachImportIsIndependent() {
        val file = zip(v2)
        val (menu, photos) = MenuArchive.read(file, emptyList())
        val again = MenuArchive.read(file, emptyList()).menu
        assertNotEquals(menu.id, again.id)
        assertEquals(4, (menu.dishes + again.dishes).map { it.id }.distinct().size)
        assertEquals("lake:food/rice", menu.dishes.first().foodId)
        assertEquals("自家卤饭", menu.dishes.first().name)
        assertFalse(menu.dishes.first().isHandwritten)
        assertTrue(menu.dishes.last().isHandwritten)
        assertEquals("photos/1.jpg", menu.dishes.last().photo)
        assertArrayEquals(jpg, photos.getValue("photos/1.jpg"))
        assertEquals(setOf("咸鲜"), menu.dishes.first().flavors)
        assertEquals(Combination("赶车", mapOf("a" to 1)), menu.defaultCombination)
    }

    private val withHints = v2.replace(""""appearance":{},"tags":[]""",
        """"source":{"id":"@lake/base","name":"湖畔","version":"1.2.0","homepage":"https://example.org/rice"},
           "appearance":{"lettering.png":{"id":"@lake/ink","name":"落笔","version":"1.0.0"}},
           "tags":[{"id":"lake:tag/local","name":"本帮","facet":"lake:facet/city","facetName":"菜系"}]""")

    @Test fun missingSourcesAndTagsSurviveRestartLooseRowsAndPersonalEdits() {
        val menu = MenuArchive.read(zip(withHints), emptyList()).menu
        val lobby = FamilyLobby().save(menu)
        val draft = lobby.begin().toggleDish(menu.dishes.first())
        val next = MenuCodec.decode(MenuCodec.encode(lobby.edit(draft))).begin()
        val row = next.looseDishes().single()
        val added = next.toggleDish(row).writeDish(row.copy(name = "自己的名字")).acceptDish()!!
        val stored = MenuCodec.decode(MenuCodec.encode(lobby.save(added.menu))).active!!.dishes.last()
        assertEquals("自己的名字", stored.name)
        assertEquals("@lake/base", stored.reference!!.source!!.id)
        assertEquals("落笔", stored.reference!!.appearance.getValue("lettering.png").name)
        assertEquals("本帮", stored.reference!!.tags.single().name)
    }

    private val rice = "lake:food/rice"
    private val dir = "assets/lake/food/rice/"

    private fun pack(key: String, vararg paths: String, tags: Boolean = false): ResourcePack {
        val info = PackManifest("@lake/$key", key, "1.0.0", listOf("甲"), null, null,
            "https://example.org/$key", null, emptyMap())
        val foods = paths.filter { it.endsWith("food.json") }.associate {
            val id = foodIdAt(it)!!
            id to PackFood(id, "卤饭", emptyList(), emptyList(), if (tags) listOf("lake:tag/local") else emptyList(), null)
        }
        val labels = if (!tags) emptyMap() else mapOf(
            "assets/lake/facet/city.json" to PackFacet("lake:facet/city", "菜系"),
            "assets/lake/tag/local.json" to PackTag("lake:tag/local", "本帮", "lake:facet/city"))
        return ResourcePack(temp.newFile(), info, (paths.toList() + labels.keys).associateWith { 1L to 0L }, foods,
            mapOf(dir + "model.tray" to listOf(TraySlot("rice", null, 0, 3, true))), labels)
    }

    private fun send(menu: MealMenu, library: PackLibrary): File = temp.newFile().also {
        MenuArchive.write(it.outputStream(), menu, library) { jpg }
    }

    @Test fun exportsOnlySelectedPhotosAndEffectiveSourcesAndDoesNotLoseThemAtTheNextOfflineHop() {
        val library = PackLibrary(listOf(
            pack("paint", dir + "textures/rice.png"), pack("tray", dir + "model.tray"),
            pack("backup", dir + "preview.webp"), pack("base", dir + "food.json", tags = true),
            pack("shadow", dir + "food.json", dir + "textures/rice.png"),
            pack("unrelated", "assets/lake/food/other/food.json")))
        val menu = MenuArchive.read(zip(v2), emptyList()).menu
        val archive = send(menu, library)
        ZipFile(archive).use { zip ->
            assertEquals(setOf("menu.json", "photos/1.jpg"), zip.entries().asSequence().map { it.name }.toSet())
            val text = zip.getInputStream(zip.getEntry("menu.json")).bufferedReader().use { it.readText() }
            val root = JSONObject(text)
            assertEquals(2, root.getInt("version"))
            assertEquals(setOf("format", "version", "menu", "references"), root.keys().asSequence().toSet())
            for (omit in listOf(menu.id, menu.dishes.first().id, "backup", "unrelated", "shadow", "preview.webp"))
                assertFalse(text.contains(omit))
        }
        val first = MenuArchive.read(archive, emptyList())
        val saved = MenuCodec.decode(MenuCodec.encode(FamilyLobby().save(first.menu))).active!!
        val next = MenuArchive.read(send(saved, PackLibrary()), emptyList())
        for ((copy, photos) in listOf(first, next)) {
            val row = copy.dishes.first()
            assertEquals(rice, row.foodId)
            assertEquals("自家卤饭", row.name)
            val ref = row.reference!!
            assertEquals("@lake/base", ref.source!!.id)
            assertEquals("https://example.org/base", ref.source!!.homepage)
            assertEquals(mapOf("model.tray" to "@lake/tray", "textures/rice.png" to "@lake/paint"),
                ref.appearance.mapValues { it.value.id })
            assertEquals("lake:tag/local", ref.tags.single().id)
            assertTrue(copy.dishes.last().isHandwritten)
            assertArrayEquals(jpg, photos.getValue(copy.dishes.last().photo!!))
            assertEquals(menu.defaultCombination, copy.defaultCombination)
        }
    }

    @Test fun missingCountsFollowDefinitionsNotPackageNamesAndAppearanceFollowsWinningFiles() {
        val base = pack("base", dir + "food.json", "assets/lake/food/soup/food.json")
        val ink = pack("ink", dir + "lettering.png")
        val library = PackLibrary(listOf(ink, base))
        val dish = MenuDish("rice", "卤饭", foodId = rice).rememberSource(library)
        val soup = MenuDish("soup", "汤", foodId = "lake:food/soup").rememberSource(library)
        val hand = MenuDish("hand", "卤饭")
        val selected = MealMenu("local", Meal.DINNER, "相聚", emptyList(), listOf(dish, soup, hand))
        val offline = PackLibrary(emptyList(), listOf(base))
        val copy = MenuArchive.read(send(selected, offline), emptyList()).menu
        val unavailable = copy.availability(offline)
        assertEquals(2, unavailable.missingCount)
        assertEquals(listOf("卤饭", "汤"), unavailable.missing.single().dishes.map { it.name })
        assertEquals("@lake/base", unavailable.missing.single().pack!!.id)
        assertEquals(0, unavailable.differentCount)
        val other = pack("other", dir + "food.json", "assets/lake/food/soup/food.json")
        val different = copy.availability(PackLibrary(listOf(other)))
        assertEquals(0, different.missingCount)
        assertEquals(1, different.differentCount)
        assertEquals("@lake/ink", different.art.single().id)
        assertEquals(1, copy.availability(PackLibrary(listOf(pack("higher", dir + "lettering.png"), ink, other))).differentCount)
        assertTrue(copy.availability(PackLibrary(listOf(other, ink))).ready)
        assertEquals(emptyList<String>(), offline.order.enabled)
        assertEquals(listOf("@lake/base"), offline.order.disabled)
    }

    @Test fun v2RejectsUnrelatedReferencesCorruptAttachmentsAndUnsafeMetadata() {
        val invalid = listOf(
            withHints.replace("\"version\":2", "\"version\":3"),
            withHints.replace("item-2", "item-1"),
            withHints.replace("lake:food/rice", "lake:food/../rice"),
            withHints.replaceFirst("lake:food/rice", "lake:food/other"),
            withHints.replaceFirst("\"foodId\"", "\"model\":\"braise\",\"foodId\""),
            withHints.replace("\"photo\":", "\"foodId\":\"lake:food/rice\",\"photo\":"),
            withHints.replace("\"categories\":[\"a\"]", "\"categories\":[\"b\"]"),
            withHints.replace("\"a\":1", "\"a\":0"),
            withHints.replace("lake:tag/local", "lake:food/local"),
            withHints.replace("lettering.png", "../lettering.png"),
            withHints.replace("lettering.png", "textures/rice.png"),
            withHints.replace("@lake/base", "lake/base"),
            withHints.replace("湖畔", "湖\\n畔"),
            withHints.replace("湖畔", "湖畔\",\"secret\":\"配置"),
            withHints.replace("\"tags\":", "\"tags\":[],\"tags\":"),
            withHints.replace("https://example.org", "file:///device"),
            withHints.replace("https://example.org", "https://example.org@elsewhere.test"),
            withHints.replace("https://example.org", "intent://other"),
        )
        invalid.forEachIndexed { i, bad ->
            assertNotEquals(bad, withHints)
            assertThrows("v2 #$i", MenuFileError::class.java) { MenuArchive.read(zip(bad), emptyList()) }
        }
        for (bad in listOf(null, "../1.jpg", "photos/2.jpg")) {
            assertThrows(MenuFileError::class.java) { MenuArchive.read(zip(withHints, bad), emptyList()) }
        }
    }

    @Test fun aResourcePackInTheMenuPickerExplainsWhereToOpenItInstead() {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { zip ->
            zip.putNextEntry(ZipEntry("manifest.json"))
            zip.write("""{"format":1,"id":"@home/demo","name":"例子","version":"1.0.0","authors":["甲"]}""".toByteArray())
            zip.putNextEntry(ZipEntry(dir + "food.json"))
            zip.write("""{"name":"饭"}""".toByteArray())
        }
        val error = assertThrows(MenuFileError::class.java) { MenuArchive.read(file, emptyList()) }
        assertTrue(error.message!!.contains("设置 → 资源包"))
    }

    @Test fun oldBraiseAndHandPhotoUpgradeThroughTheSameV2WriterWithoutSharingALocalIdentity() {
        val old = MealMenu("mine", Meal.DINNER, "家常", emptyList(), listOf(
            MenuDish("braise", "红烧肉饭", "braise"), MenuDish("my-hand", "红烧肉饭", photo = "mine.jpg")))
        val file = temp.newFile()
        MenuArchive.write(file.outputStream(), old, emptyList()) { jpg }
        val upgraded = MenuArchive.read(file, emptyList()).menu
        val (copy, photos) = MenuArchive.read(send(upgraded, PackLibrary()), emptyList())
        assertEquals("shiyun:food/braise", copy.dishes.first().foodId)
        assertEquals("braise", copy.dishes.first().model)
        assertTrue(copy.dishes.last().isHandwritten)
        assertArrayEquals(jpg, photos.getValue(copy.dishes.last().photo!!))
        assertTrue(copy.dishes.none { row -> upgraded.dishes.any { it.id == row.id } })
        val bad = upgraded.copy(dishes = listOf(upgraded.dishes.first().copy(foodId = "other:food/rice")))
        assertThrows(MenuFileError::class.java) { send(bad, PackLibrary()) }
    }
}
