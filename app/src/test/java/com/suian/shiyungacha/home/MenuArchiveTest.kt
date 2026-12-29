package com.suian.shiyungacha

import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.util.UUID
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream

class MenuArchiveTest {
    @get:Rule val folder = TemporaryFolder()
    private val catalog = listOf(Food("shaomai", "糯米烧卖"), Food("tea_egg", "茶叶蛋"))
    private val groups = categoriesFor(Meal.BREAKFAST).map {
        if (it.id == "点心") it.copy(name = "小吃") else it
    } + MenuCategory("snack", "下午茶")
    private val empty = MealMenu("my-menu", Meal.BREAKFAST, "到家 🍵", groups,
        presets = listOf(Combination("周末", linkedMapOf("snack" to 1, "点心" to 2))), selected = "周末")
    private val card = "01111111-2222-4333-8444-555555555555.jpg"
    private val bytes = byteArrayOf(1, 2, 3)
    private val hand = MenuDish("handwritten", "糯米烧卖", groups = setOf("snack", "点心"),
        flavors = setOf("咸鲜"), methods = setOf("蒸制"), ingredients = setOf("米谷"), photo = card)
    private val chosen = empty.copy(dishes = listOf(
        MenuDish("shaomai", "糯米烧卖", "shaomai", setOf("主食", "点心"), setOf("咸鲜", "浓香"),
            setOf("蒸制"), setOf("米谷", "面粉")),
        hand,
        hand.copy(id = "old-2-3", groups = setOf(UNGROUPED), photo = null),
    ))

    private fun export(menu: MealMenu, photo: (String) -> ByteArray = { error("不应读取照片") }): File =
        folder.newFile().also { file ->
            file.outputStream().use { MenuArchive.write(it, menu, catalog, photo) }
        }

    private fun manifest(menu: MealMenu = empty) = JSONObject()
        .put("format", "shiyun-menu").put("version", 1).put("menu", MenuCodec.menu(menu, legacyZip = true))

    private fun pack(json: String, vararg attachments: Pair<String, ByteArray>) =
        zip("menu.json" to json.encodeToByteArray(), *attachments)

    private fun zip(vararg entries: Pair<String, ByteArray>): File =
        folder.newFile().also { file ->
            ZipOutputStream(file.outputStream()).use { zip ->
                for ((name, data) in entries) {
                    zip.putNextEntry(ZipEntry(name))
                    zip.write(data)
                    zip.closeEntry()
                }
            }
        }

    private fun reject(file: File, label: String = "读取") {
        val error = assertThrows(label, MenuFileError::class.java) { MenuArchive.read(file, catalog) }
        assertTrue(error.message.orEmpty().any { it in '一'..'龥' })
        assertFalse(error.message.orEmpty().contains(file.path))
        assertFalse(error.message.orEmpty().contains("private-name"))
    }

    @Test fun onePortableMenuKeepsSelectionsAndCreatesIndependentCopies() {
        val file = export(chosen) { assertEquals(card, it); bytes }
        ZipFile(file).use { zip ->
            assertEquals(setOf("menu.json", "photos/1.jpg"), zip.entries().asSequence().map { it.name }.toSet())
            val text = zip.getInputStream(zip.getEntry("menu.json")).bufferedReader().use { it.readText() }
            assertFalse(text.contains(card))
            assertFalse(text.contains("tea_egg"))
            assertFalse(text.contains("foodId"))
            assertFalse(text.contains(chosen.id))
            assertFalse(text.contains(hand.id))
            val manifest = JSONObject(text)
            assertEquals("shiyun-menu", manifest.getString("format"))
            assertEquals(1, manifest.getInt("version"))
        }
        val (menu, photos) = MenuArchive.read(file, catalog)
        val again = MenuArchive.read(file, catalog).menu
        assertEquals(setOf("photos/1.jpg"), photos.keys)
        assertArrayEquals(bytes, photos.getValue("photos/1.jpg"))
        assertEquals(chosen.copy(id = menu.id, dishes = listOf(
            chosen.dishes[0],
            hand.copy(id = menu.dishes[1].id, photo = "photos/1.jpg"),
            chosen.dishes[2].copy(id = menu.dishes[2].id),
        )), menu)
        val ids = listOf(menu, again).flatMap { listOf(it.id) + it.dishes.drop(1).map(MenuDish::id) }
        assertEquals(6, ids.map(UUID::fromString).distinct().size)
        assertEquals(card, chosen.dishes[1].photo)
    }

    @Test fun v1UsesOnlyTheFrozenTwentyOneKeysAndNeverConvertsSameNamedHandwriting() {
        val rice = MenuDish("braise", "红烧肉饭", "braise")
        val handwritten = MenuDish("hand-1", "红烧肉饭")
        val source = empty.copy(dishes = listOf(rice, handwritten))
        val json = manifest(source)
        val original = pack(json.toString())
        for (available in listOf(emptyList(), listOf(Food("braise", "其他菜"), Food("another", "红烧肉饭")))) {
            val imported = MenuArchive.read(original, available).menu
            assertEquals(rice, imported.dishes.first())
            assertEquals("shiyun:food/braise", imported.dishes.first().foodId)
            assertTrue(imported.dishes.last().isHandwritten)
        }
        val row = json.getJSONObject("menu").getJSONArray("dishes").getJSONObject(0)
        row.put("foodId", "shiyun:food/braise")
        reject(pack(json.toString()))
        row.remove("foodId")
        row.put("model", "tea_egg")
        reject(pack(json.toString()))
        // v1 不能表示的引用不得被悄悄改成手写菜。
        assertThrows(MenuFileError::class.java) {
            export(empty.copy(dishes = listOf(handwritten.copy(foodId = "home:food/rice"))))
        }
    }

    @Test fun onlyMenusWithValidNamesIdentitiesAndReferencesCanTravelEitherWay() {
        val food = chosen.dishes.first()
        val plain = hand.copy(photo = null)
        fun dishes(vararg items: MenuDish) = empty.copy(dishes = items.toList())
        fun counts(vararg entries: Pair<String, Int>) =
            empty.copy(presets = listOf(Combination("周末", mapOf(*entries))))
        val invalid = listOf(
            empty.copy(name = " \u200D "), empty.copy(name = "早\n餐"), empty.copy(id = ""),
            empty.copy(categories = groups + MenuCategory("snack", "宵夜")),
            empty.copy(categories = groups + MenuCategory("other", "小吃")),
            empty.copy(categories = groups + MenuCategory("x", "\uFE0F")),
            empty.copy(categories = groups.map { if (it.id == UNGROUPED) it.copy(name = "别的") else it }),
            dishes(plain, plain.copy(name = "豆腐")), dishes(plain.copy(id = "tea_egg")),
            dishes(plain.copy(name = "\u200D")), dishes(plain.copy(groups = setOf("丢失"))),
            dishes(food.copy(id = "another")), dishes(food.copy(name = "豆浆")),
            dishes(food.copy(id = "unknown", model = "unknown")),
            empty.copy(presets = empty.presets + empty.presets),
            empty.copy(presets = listOf(Combination(" ")), selected = null),
            empty.copy(selected = "不在这里"),
            counts("已删除" to 1), counts("点心" to 0), counts("点心" to -1),
            counts("主食" to 400, "点心" to 113), counts("主食" to Int.MAX_VALUE, "饮品" to 2),
        )
        for ((index, menu) in invalid.withIndex()) {
            val source = pack(manifest(menu).toString())
            reject(source, "读取 #$index")
            assertThrows("导出 #$index", MenuFileError::class.java) { export(menu) }
        }
        val large = counts("主食" to 500, "点心" to 12)
        val copy = MenuArchive.read(export(large), catalog)
        assertEquals(large.copy(id = copy.menu.id), copy.menu)
        assertTrue(copy.photos.isEmpty())
    }

    @Test fun manifestRequiresTheExactVersionedSchemaEvenWhereLocalJsonWouldCoerceValues() {
        val valid = manifest(empty.copy(dishes = listOf(hand.copy(photo = null)))).toString()
        val invalid = listOf(
            valid.replace("shiyun-menu", "private-name"),
            valid.replace("\"version\":1", "\"version\":2"),
            valid.replace("\"version\":1", "\"version\":\"1\""),
            valid.replace("\"version\":1", "\"version\":1,\"version\":1"),
            valid.replace("BREAKFAST", "private-name"),
            valid.replace("\"my-menu\"", "123"),
            valid.replace("\"snack\":1", "\"snack\":\"1\""),
            valid.replace("\"snack\":1", "\"snack\":1.8"),
            valid.replace("\"snack\":1", "\"snack\":4294967297"),
            valid.replace("\"snack\":1", "\"snack\":1,\"snack\":2"),
            valid.replace("[\"蒸制\"]", "[\"蒸制\",\"蒸制\"]"),
            valid.replace("[\"蒸制\"]", "false"),
            valid.replace("\"methods\"", "\"private-name\""),
            valid.replace("\"methods\"", "\"extra\":{},\"methods\""),
            valid.replace("\"咸鲜\"", "\"\\ud800咸鲜\""),
            valid + "{}", valid.dropLast(1), "not json", "[".repeat(30_000),
        )
        for ((index, text) in invalid.withIndex()) {
            assertNotEquals(valid, text)
            reject(pack(text), "清单 #$index")
        }
        val custom = empty.copy(name = "🥢 家里「[{}]」 / A:B \"\\\\\"", selected = null)
        val parcel = MenuArchive.read(pack(manifest(custom).toString(2)), catalog)
        assertEquals(custom.copy(id = parcel.menu.id), parcel.menu)
    }

    @Test fun photoReferencesAreBoundToTheEntireSetOfNumberedAttachmentsNotLocalFiles() {
        fun withPhoto(key: String) = manifest(empty.copy(dishes = listOf(hand.copy(photo = key)))).toString()
        val key = "photos/1.jpg"
        val valid = withPhoto(key)
        reject(pack(valid))
        reject(pack(valid, key to byteArrayOf()))
        reject(pack(valid, key to bytes, "photos/2.jpg" to bytes))
        reject(pack(valid, key to bytes, "private-name" to bytes))
        reject(pack(withPhoto("menu.json")))
        for (path in listOf(card, "../private-name", "photos/../private-name", "/private-name", "photos\\1.jpg")) {
            reject(pack(withPhoto(path), path to bytes))
        }
        var reads = 0
        val two = empty.copy(dishes = listOf(hand, hand.copy(id = "h2")))
        val parcel = MenuArchive.read(export(two) { reads++; bytes }, catalog)
        assertEquals(1, reads)
        assertEquals(listOf(key, key), parcel.menu.dishes.map { it.photo })
        assertEquals(setOf(key), parcel.photos.keys)
    }

    @Test fun requireCompleteZipWithConsistentLocalHeadersDirectoryAndChecksums() {
        val data = export(empty).readBytes()
        fun broken(change: ByteArray.() -> Unit) =
            reject(folder.newFile().apply { writeBytes(data.clone().apply(change)) })
        val central = data.toString(Charsets.ISO_8859_1).lastIndexOf("PK\u0001\u0002")
        assertTrue(central > 0)
        broken { this[30] = 'x'.code.toByte() } // 只有本地头的条目名称被替换
        broken { this[central + 16]++ } // 目录 CRC
        broken { this[central + 24]-- } // 谎报解压长度
        reject(folder.newFile().apply { writeBytes(data.copyOf(data.size - 1)) })
        reject(folder.newFile().apply { writeBytes(data.copyOf(central)) })
        reject(folder.newFile().apply { writeBytes(data + data) })
        val invalidUtf8 = manifest().toString().encodeToByteArray().also {
            it[it.indexOfFirst { b -> b < 0 }] = 0xFF.toByte()
        }
        reject(zip("menu.json" to invalidUtf8))
        val two = pack(manifest().toString(), "menu.jsox" to manifest().toString().encodeToByteArray())
        val duplicate = two.readBytes().toString(Charsets.ISO_8859_1).replace("menu.jsox", "menu.json")
        two.writeBytes(duplicate.toByteArray(Charsets.ISO_8859_1))
        reject(two)
    }

    @Test fun namesCanBeStoredAndExportedAgainIncludingEmojiAtTheNameLimit() {
        val original = empty.copy(name = "家".repeat(4094) + "🍵",
            dishes = listOf(hand.copy(name = "\uFEFF豆浆 / \"少糖\"", photo = null)))
        val first = MenuArchive.read(export(original), catalog).menu
        val stored = MenuCodec.decode(MenuCodec.encode(FamilyLobby().save(first))).active!!
        val again = MenuArchive.read(export(stored), catalog).menu
        assertEquals(original.name, again.name)
        assertEquals(original.dishes.single().name, again.dishes.single().name)
        for (bad in listOf(original.name + "家", "家\uFFFE", "家\uFFFF")) {
            val menu = empty.copy(name = bad)
            reject(pack(manifest(menu).toString()))
            assertThrows(MenuFileError::class.java) { export(menu) }
        }
    }

    @Test fun compressedSizeIsNotTheBudgetForManifestPhotosOrWholeMenu() {
        val limit = 2 * 1024 * 1024
        val full = ByteArray(limit)
        val one = empty.copy(dishes = listOf(hand))
        val large = MenuArchive.read(export(one) { full }, catalog)
        assertArrayEquals(full, large.photos.getValue("photos/1.jpg"))
        assertThrows(MenuFileError::class.java) { export(one) { ByteArray(limit + 1) } }
        assertThrows(MenuFileError::class.java) { export(one) { byteArrayOf() } }
        reject(pack(manifest(large.menu).toString(), "photos/1.jpg" to ByteArray(limit + 1)))
        reject(pack(manifest().toString() + " ".repeat(limit)))

        val twelve = empty.copy(dishes = (1..12).map { hand.copy(id = "h$it", photo = "$it.jpg") })
        assertThrows(MenuFileError::class.java) { export(twelve) { full } }
        val packed = twelve.copy(dishes = twelve.dishes.map { it.copy(photo = "photos/" + it.photo) })
        val attachments = packed.dishes.map { it.photo!! to full }.toTypedArray()
        reject(pack(manifest(packed).toString(), *attachments))
    }
}
