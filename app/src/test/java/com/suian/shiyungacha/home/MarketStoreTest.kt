package com.suian.shiyungacha

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.security.KeyPairGenerator
import java.security.MessageDigest
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.util.Base64
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class MarketStoreTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")
    private fun store() = PackStore(folder) { _, _ -> }
    private val coffee = "campus:food/coffee"
    private val title = "assets/campus/food/coffee/lettering.png"

    private fun archive(
        pack: String, version: String, vararg files: Pair<String, String>, dependencies: String = "{}",
    ): ByteArray {
        val output = ByteArrayOutputStream()
        ZipOutputStream(output).use { zip ->
            fun put(path: String, data: String) {
                zip.putNextEntry(ZipEntry(path).apply { time = 0 })
                zip.write(data.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"$pack","version":"$version","name":"手作",
                "authors":["家人"],"dependencies":$dependencies}""")
            files.forEach { (path, data) -> put(path, data) }
        }
        return output.toByteArray()
    }

    private fun digest(bytes: ByteArray) = MessageDigest.getInstance("SHA-256")
        .digest(bytes).joinToString("") { "%02x".format(it) }

    private fun dish(
        version: String, name: String, id: String = coffee, preview: String? = null,
        extra: Map<String, String> = emptyMap(), key: String = "a".repeat(64),
        tags: String = "[]", dependencies: String = "{}",
    ): MarketFile {
        val namespace = id.substringBefore(':')
        val pack = "@$namespace/food-${id.substringAfter('/')}"
        val dir = foodDirectory(id)
        val assets = buildMap {
            put(dir + "food.json", """{"name":"$name","tags":$tags}""")
            if (preview != null) put(dir + "preview.webp", preview)
            putAll(extra)
        }
        val bytes = archive(pack, version, *assets.toList().toTypedArray(), dependencies = dependencies)
        val item = MarketItem(id, pack, version, name, "", "饮品", emptyList(), emptyList(), emptyList(),
            false, bytes.size.toLong(), digest(bytes), "dish.sypack", "thumb.webp", "b".repeat(64), 1)
        val source = MarketSource(namespace, "校园小摊", "家人", "自制", "", "", 1,
            key, listOf(item), "https://example.org/shiyun-index.json")
        return MarketFile(source, item, temp.newFile().apply { writeBytes(bytes) })
    }

    @Test fun independentDownloadSurvivesRestartWithoutBecomingAnOrderRow() {
        val store = store()
        val first = dish("1.0.0", "咖啡", preview = "杯")
        val added = store.commitMarket(store.open(), listOf(first))
        assertTrue(first.file.delete())
        assertEquals(PackOrder(emptyList(), emptyList()), added.order)
        assertTrue(added.installed.isEmpty())
        assertEquals(MarketInstalled(coffee, "1.0.0", "咖啡", "a".repeat(64), true, false, "校园小摊"),
            added.market.getValue(coffee))
        val offline = store().open()
        assertEquals(added.market, offline.market)
        assertEquals("咖啡", offline.foods.getValue(coffee).name)
        assertEquals("杯", offline.preview(coffee)!!.decodeToString())
    }

    @Test fun updateKeepsLocalOrderAndDisableStateAndOnlyPreviousVersionCanRollBack() {
        val store = store()
        val first = dish("1.0.0", "咖啡", preview = "旧杯")
        val added = store.commitMarket(store.open(), listOf(first))
        val ink = archive("@home/ink", "1.0.0", title to "手写")
        val local = store.preview(ink.inputStream()).use { store.install(it) }
        val stopped = store.editMarket(local, coffee, MarketEdit.DISABLE)
        assertFalse(stopped.defines(coffee))
        val changed = store.commitMarket(stopped, listOf(dish("1.0.1", "咖啡")))
        assertFalse(changed.market.getValue(coffee).enabled)
        assertFalse(changed.defines(coffee))
        assertNull(changed.provider(title))
        assertThrows(PackError::class.java) { store.editMarket(local, coffee, MarketEdit.ENABLE) }
        val cold = store()
        val back = cold.editMarket(cold.open(), coffee, MarketEdit.ENABLE)
        assertEquals(local.order, back.order)
        assertEquals("手写", back.lettering(coffee)!!.decodeToString())
        assertNull(back.preview(coffee))
        assertEquals("旧杯", added.preview(coffee)!!.decodeToString())
        assertTrue(back.market.getValue(coffee).canRollback)
        val returned = cold.editMarket(back, coffee, MarketEdit.ROLLBACK)
        assertEquals("1.0.0", returned.market.getValue(coffee).version)
        assertEquals("旧杯", returned.preview(coffee)!!.decodeToString())
        val again = store()
        val restored = again.editMarket(again.open(), coffee, MarketEdit.ROLLBACK)
        assertEquals("1.0.1", restored.market.getValue(coffee).version)
        assertNull(restored.preview(coffee))
        val removed = again.editMarket(restored, coffee, MarketEdit.REMOVE)
        assertFalse(removed.defines(coffee))
        assertTrue(removed.market.isEmpty())
        assertEquals(local.order, removed.order)
        assertTrue(store().open().market.isEmpty())
        assertEquals(1, folder.listFiles()!!.count { it.extension == "sypack" })
    }

    @Test fun rejectedBatchLeavesAllCopiesAndThePreviousSnapshotUntouched() {
        val store = store()
        val original = store.commitMarket(store.open(), listOf(dish("1.0.0", "咖啡")))
        val index = folder.resolve("index.json").readText()
        val persisted = folder.list()!!.toSet()
        val extra = dish("1.0.0", "豆浆", id = "campus:food/soy")
        val update = dish("1.0.1", "咖啡")
        val badSize = update.item.copy(bytes = update.item.bytes + 1)
        val broken = dish("1.0.1", "咖啡").also { it.file.writeBytes(byteArrayOf(1)) }
        val badHash = update.item.copy(sha256 = "0".repeat(64))
        val incompatible = update.item.copy(minFormat = 2)
        fun MarketItem.changed() = update.copy(item = this, source = update.source.copy(foods = listOf(this)))
        val rejected = listOf(
            "同版替换" to dish("1.0.0", "冒名拿铁"),
            "同名空间换密钥" to dish("1.0.1", "咖啡", key = "b".repeat(64)),
            "同源其他 ID 换密钥" to dish("1.0.1", "奶茶", id = "campus:food/tea", key = "b".repeat(64)),
            "挪用 ID" to update.copy(source = update.source.copy(namespace = "other")),
            "目录未收录" to update.copy(source = update.source.copy(foods = listOf(extra.item))),
            "伪造版本" to update.item.copy(version = "1.1.0").changed(),
            "冒用名字" to update.item.copy(name = "别的菜").changed(),
            "降级" to dish("0.9.0", "咖啡"),
            "压缩包损坏" to broken,
            "大小" to badSize.changed(),
            "摘要" to badHash.changed(),
            "版本不兼容" to incompatible.changed(),
            "夹带覆盖" to dish("1.0.1", "咖啡", extra = mapOf("assets/shiyun/food/egg/lettering.png" to "字")),
            "夹带多菜" to dish("1.0.1", "咖啡", extra = mapOf("assets/campus/food/rice/food.json" to """{"name":"饭"}""")),
            "绑定其他菜" to dish("1.0.1", "咖啡", extra = mapOf("assets/campus/bindings/set.json" to "{}")),
            "夹带分栏" to dish("1.0.1", "咖啡", extra = mapOf("assets/campus/facet/f.json" to """{"name":"色"}""")),
            "引用其他来源" to dish("1.0.1", "咖啡", tags = """["shiyun:tag/sweet"]"""),
            "缺标签" to dish("1.0.1", "咖啡", tags = """["campus:tag/sweet"]"""),
            "依赖整包" to dish("1.0.1", "咖啡", dependencies = """{"@campus/all":"1.0.0"}"""),
        )
        for ((reason, bad) in rejected) {
            assertThrows(reason, PackError::class.java) { store.commitMarket(original, listOf(extra, bad)) }
            assertSame(reason, original, store.open())
            assertEquals(reason, persisted, folder.list()!!.toSet())
            assertEquals(reason, index, folder.resolve("index.json").readText())
        }
        val installed = store.commitMarket(original, listOf(update, extra, update))
        assertEquals(setOf(coffee, "campus:food/soy"), installed.market.keys)
        assertEquals(3, folder.listFiles()!!.count { it.extension == "sypack" })
        val returned = store.editMarket(installed, coffee, MarketEdit.ROLLBACK)
        assertThrows(PackError::class.java) { store.commitMarket(returned, listOf(dish("1.0.1", "变更过的咖啡"))) }
    }

    private val official = "shiyun:food/coffee"
    private val egg = "shiyun:food/egg"
    private fun assets(items: List<MarketFile>): MutableMap<String, ByteArray> {
        val files = mutableMapOf<String, ByteArray>()
        val foods = JSONArray()
        for (download in items) {
            val item = download.item
            val path = "dish-${item.slug}-${item.version}.sypack"
            files["market/$path"] = download.file.readBytes()
            foods.put(JSONObject().put("id", item.id).put("packId", item.packId)
                .put("version", item.version).put("name", item.name).put("description", "")
                .put("theme", item.theme).put("categories", JSONArray()).put("tags", JSONArray())
                .put("aliases", JSONArray()).put("featured", item.id != official).put("bytes", item.bytes)
                .put("sha256", item.sha256).put("url", path).put("preview", "thumb-${item.slug}.webp")
                .put("previewSha256", item.previewSha256).put("minFormat", 1))
        }
        val payload = JSONObject().put("namespace", "shiyun").put("name", "食运官方")
            .put("author", "家人").put("license", "自制").put("description", "")
            .put("homepage", "").put("revision", 2).put("foods", foods).toString().encodeToByteArray()
        val keys = KeyPairGenerator.getInstance("EC").apply { initialize(ECGenParameterSpec("secp256r1")) }.generateKeyPair()
        val signature = Signature.getInstance("SHA256withECDSA").run {
            initSign(keys.private)
            update(payload)
            sign()
        }
        fun encode(data: ByteArray) = Base64.getEncoder().encodeToString(data)
        files["market/shiyun-index.json"] = JSONObject().put("format", 1).put("key", encode(keys.public.encoded))
            .put("payload", encode(payload)).put("signature", encode(signature)).toString().encodeToByteArray()
        return files
    }

    private fun family(open: (String) -> InputStream) = PackStore.marketFamily(folder, open) { _, _ -> }

    @Test fun firstRunCopiesOnlySignedFeaturedDishesAndNeverRestoresRemovedOnes() {
        val apk = assets(listOf(dish("1.0.0", "茶叶蛋", egg), dish("1.0.1", "咖啡", official)))
        apk.remove("market/dish-coffee-1.0.1.sypack")
        val store = family { apk.getValue(it).inputStream() }
        val path = "market/dish-egg-1.0.0.sypack"
        val genuine = apk.put(path, dish("1.0.0", "狸猫蛋", egg).file.readBytes())!!
        assertThrows(PackError::class.java) { store.open() }
        assertTrue(folder.list()!!.isEmpty())
        apk[path] = genuine
        val opened = store.open()
        assertEquals(setOf(egg), opened.foods.keys)
        assertTrue(opened.market.getValue(egg).enabled)
        assertTrue(opened.installed.isEmpty())
        assertThrows(PackError::class.java) { store.commitMarket(opened, listOf(dish("1.0.1", "咖啡", official))) }
        store.editMarket(opened, egg, MarketEdit.REMOVE)
        val cold = family { error("冷读不应重新导入 $it") }.open()
        assertTrue(cold.market.isEmpty())
        assertTrue(cold.foods.isEmpty())
    }

    private fun oldPack(cup: String = "旧杯") = archive("@shiyun/base", "1.2.0",
        foodDirectory(egg) + "food.json" to """{"name":"茶叶蛋"}""",
        foodDirectory(official) + "food.json" to """{"name":"咖啡"}""",
        foodDirectory(official) + "preview.webp" to cup,
        foodDirectory(official) + "lettering.png" to "旧字")

    @Test fun existingPacksKeepTheirOrderAndBackupsAndNeverCountTowardsTheFirstSixteen() {
        val local = PackStore(folder, { oldPack().inputStream() }) { _, _ -> }
        local.preview(oldPack("手绘杯子").inputStream(), compareUpdates = true).use { local.install(it) }
        val side = archive("@home/rice", "1.0.0", "assets/home/food/rice/food.json" to """{"name":"米饭"}""")
        val before = local.preview(side.inputStream()).use { local.install(it, position = null) }
        val selected = listOf(dish("1.0.0", "茶叶蛋", egg)) + (1..15).map {
            dish("1.0.0", "精选$it", "shiyun:food/test$it")
        }
        val apk = assets(selected + dish("1.0.0", "咖啡", official))
        val phone = family { apk.getValue(it).inputStream() }
        val opened = phone.open()
        assertEquals(selected.map { it.item.id }.toSet(), opened.market.keys)
        assertEquals(16, opened.market.size)
        assertEquals(before.order, opened.order)
        assertEquals(before.previous, opened.previous)
        assertEquals(before.installed, opened.installed)
        assertEquals(before.source(egg), opened.source(egg))
        assertEquals("手绘杯子", opened.preview(official)!!.decodeToString())
        assertThrows(PackError::class.java) { phone.editMarket(opened, official, MarketEdit.DISABLE) }
        val stopped = phone.editMarket(opened, egg, MarketEdit.DISABLE)
        assertEquals(before.source(egg), stopped.source(egg))
        val withoutLocal = phone.apply(stopped, stopped.order.place("@shiyun/base", null))
        assertFalse(withoutLocal.defines(egg))
        val marketOnly = phone.editMarket(withoutLocal, egg, MarketEdit.ENABLE)
        assertEquals("@shiyun/food-egg", marketOnly.source(egg)!!.manifest.id)
        val removed = phone.editMarket(marketOnly, egg, MarketEdit.REMOVE)
        val cold = family { error("已装过精选，不能补回 $it") }.open()
        assertEquals(15, cold.market.size)
        assertEquals(removed.market, cold.market)
        assertEquals(removed.order, cold.order)
        assertEquals(before.previous, cold.previous)
    }

    @Test fun evenAnEmptyPreviouslySeededPackIndexGetsTheFirstMarketSelectionOnce() {
        val local = PackStore(folder, { oldPack().inputStream() }) { _, _ -> }
        val first = local.open()
        local.apply(first, first.order.remove("@shiyun/base"))
        val apk = assets(listOf(dish("1.0.0", "茶叶蛋", egg)))
        val opened = family { apk.getValue(it).inputStream() }.open()
        assertTrue(opened.installed.isEmpty())
        assertEquals(setOf(egg), opened.market.keys)
        assertEquals(opened.market, family { error("不要重复安装 $it") }.open().market)
    }

    @Test fun twoDishesCanShareALabelButSameVersionCannotChangeItsMeaning() {
        val store = store()
        fun sweet(id: String, name: String, label: String, version: String = "1.0.0") = dish(version, name, id,
            tags = """["campus:tag/sweet"]""", extra = mapOf(
                "assets/campus/tag/sweet.json" to """{"name":"$label","facet":"campus:facet/taste"}""",
                "assets/campus/facet/taste.json" to """{"name":"风味"}"""))
        val tea = "campus:food/tea"
        val first = sweet(coffee, "咖啡", "甜")
        val second = sweet(tea, "奶茶", "甜")
        val before = store.commitMarket(store.open(), listOf(first, second))
        assertEquals(1, before.labels.facets.size)
        assertEquals("甜", before.labels.tagsFor(tea).single().name)
        assertEquals(before.labels.tagsFor(coffee), before.labels.tagsFor(tea))
        val changed = sweet("campus:food/soy", "豆浆", "苦")
        assertThrows(PackError::class.java) { store.commitMarket(before, listOf(changed)) }
        assertSame(before, store.open())
        val newer = store.commitMarket(before, listOf(sweet(tea, "奶茶", "香甜", "1.1.0")))
        assertEquals("香甜", newer.labels.tagsFor(tea).single().name)
        assertEquals("香甜", newer.labels.tagsFor(coffee).single().name)
        val reverted = store.editMarket(newer, tea, MarketEdit.ROLLBACK)
        assertEquals("甜", reverted.labels.tagsFor(coffee).single().name)
        assertEquals(before.labels.tagsFor(tea), store().open().labels.tagsFor(tea))
    }

    @Test fun explicitLocalOverridesAndTheirRollbacksNeverTakeOwnershipOfAMarketItem() {
        val apk = assets(listOf(dish("1.0.0", "茶叶蛋", egg), dish("1.0.0", "咖啡", official)))
        val phone = family { apk.getValue(it).inputStream() }
        val seeded = phone.open()
        val eggFile = seeded.source(egg)!!.file
        fun import(bytes: ByteArray) = phone.preview(bytes.inputStream(), compareUpdates = true).use { phone.install(it) }
        val first = import(oldPack())
        assertEquals(seeded.market, first.market)
        assertEquals("@shiyun/base", first.source(egg)!!.manifest.id)
        val second = import(oldPack("新杯"))
        assertEquals("新杯", second.preview(official)!!.decodeToString())
        val returned = phone.previewPrevious(second, "@shiyun/base").use { phone.install(it) }
        assertEquals("旧杯", returned.preview(official)!!.decodeToString())
        assertEquals(seeded.market, returned.market)
        val removed = phone.apply(returned, returned.order.remove("@shiyun/base"))
        assertEquals(seeded.market, removed.market)
        assertEquals(eggFile, removed.source(egg)!!.file)
        assertFalse(removed.defines(official))
    }

    @Test fun coldReadIsolatesADamagedDownloadAndKeepsItsLastGoodCopyUntilExplicitCleanup() {
        val phone = store()
        val tea = "campus:food/tea"
        val original = phone.commitMarket(phone.open(), listOf(dish("1.0.0", "咖啡"), dish("1.0.0", "茶", tea)))
        val backup = original.source(coffee)!!.file
        val changed = phone.commitMarket(original, listOf(dish("1.0.1", "冰咖啡")))
        val index = folder.resolve("index.json").readText()
        val broken = changed.source(coffee)!!.file
        broken.writeBytes(dish("1.0.1", "调换过的咖啡").file.readBytes())

        val restart = store()
        val partial = restart.open()
        assertTrue(partial.damage!!.failures.single().contains(coffee))
        assertFalse(partial.defines(coffee))
        assertEquals("茶", partial.foods.getValue(tea).name)
        assertEquals(index, folder.resolve("index.json").readText())
        assertThrows(PackError::class.java) { restart.editMarket(partial, tea, MarketEdit.REMOVE) }
        val clean = restart.apply(partial, partial.order.copy(removeDamaged = true))
        assertTrue(backup.exists() && broken.exists())
        assertNull(clean.damage)
        assertFalse(clean.market.getValue(coffee).enabled)
        val cold = store()
        val fixed = cold.editMarket(cold.open(), coffee, MarketEdit.ENABLE)
        assertFalse(broken.exists())
        assertEquals(backup, fixed.source(coffee)!!.file)
        assertEquals("咖啡", fixed.foods.getValue(coffee).name)
    }

    @Test fun failedFirstSelectionLeavesTheEntireLocalIndexIntactAndCanBeRetried() {
        val local = PackStore(folder, { oldPack().inputStream() }) { _, _ -> }
        val before = local.preview(oldPack("自家杯子").inputStream(), compareUpdates = true).use { local.install(it) }
        val index = folder.resolve("index.json").readText()
        val saved = folder.list()!!.toSet()
        val apk = assets(listOf(dish("1.0.0", "茶叶蛋", egg), dish("1.0.0", "米饭", "shiyun:food/rice")))
        val rice = "market/dish-rice-1.0.0.sypack"
        val original = apk.put(rice, byteArrayOf(1))!!
        val phone = family { apk.getValue(it).inputStream() }
        assertThrows(PackError::class.java) { phone.open() }
        assertEquals(index, folder.resolve("index.json").readText())
        assertEquals(saved, folder.list()!!.toSet())
        assertEquals(before.foods, phone.published!!.foods)
        assertTrue(phone.published!!.market.isEmpty())
        assertEquals("自家杯子", phone.published!!.preview(official)!!.decodeToString())
        apk[rice] = original
        val retried = phone.open()
        assertEquals(before.previous, retried.previous)
        assertEquals(setOf(egg, "shiyun:food/rice"), retried.market.keys)
        val cold = family { error("断网重开无需读取 $it") }.open()
        assertEquals(retried.market, cold.market)
        assertEquals(before.installed, cold.installed)
        assertEquals(before.previous, cold.previous)
    }
}
