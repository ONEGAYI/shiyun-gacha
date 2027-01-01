package com.suian.shiyungacha

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class BundledPacksTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")
    private val index get() = File(folder, "index.json")
    private val base = "@shiyun/base"
    private val drinks = "@shiyun/drinks-soups"
    private val western = "@shiyun/western"
    private val local = "@home/family"

    private fun pack(id: String, food: String, name: String, version: String = "1.0.0"): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { zip ->
            zip.putNextEntry(ZipEntry("manifest.json"))
            zip.write("""{"format":1,"id":"$id","name":"$name","version":"$version","authors":["甲"]}""".encodeToByteArray())
            zip.putNextEntry(ZipEntry("assets/shiyun/food/$food/food.json"))
            zip.write("""{"name":"$name"}""".encodeToByteArray())
        }
        return bytes.toByteArray()
    }

    private val assets = mapOf(
        "packs/base.sypack" to pack(base, "egg", "茶叶蛋", "1.3.0"),
        "packs/drinks-soups.sypack" to pack(drinks, "coffee", "咖啡"),
        "packs/western.sypack" to pack(western, "burger", "汉堡"),
    )

    private fun family() = PackStore.family(folder, openAsset = { assets.getValue(it).inputStream() })
    private fun PackStore.add(data: ByteArray, position: Int? = 0) =
        preview(data.inputStream(), compareUpdates = true).use { install(it, position) }

    @Test fun newAndReorderedBundlesUseDeclaredPriorityAndRestoreOnlyTheChosenCopy() = runBlocking {
        val extra = BundledPack("new_dish-2", "小炒")
        val renamed = BundledPack("base", "家常菜肴")
        val files = assets + (extra.path to pack(extra.id, "egg", "香煎蛋"))
        val opened = mutableListOf<String>()
        fun store(vararg packs: BundledPack) = PackStore.family(folder, packs.toList(), openAsset = {
            opened += it
            files.getValue(it).inputStream()
        })
        val first = store(extra, renamed)
        val library = first.open()
        assertEquals(listOf(extra.path, renamed.path), opened)
        assertEquals(listOf(extra.id, base), library.order.enabled)
        assertEquals("香煎蛋", library.foods.getValue("shiyun:food/egg").name)
        assertArrayEquals(assets.getValue(renamed.path), first.bundled!!().use { it.readBytes() })
        val saved = first.apply(library, library.order.remove(extra.id).place(base, null))
        opened.clear()
        val changed = store(BundledPack.WESTERN, extra)
        val state = PackTransferState()
        state.load(changed)
        assertEquals(saved.order, state.library!!.order)
        assertTrue(opened.isEmpty())
        state.show()
        state.previewBundled(changed)
        assertSame(PackPage.ListPacks, state.page)
        state.previewBundled(changed, extra)
        state.confirm(changed, state.page as PackPage.Preview)
        assertEquals(listOf(extra.path), opened)
        assertEquals(PackOrder(listOf(extra.id), listOf(base)), PackStore(folder).open().order)
    }

    @Test fun aRepeatedIdWithAnotherNameCannotSilentlyReplaceTheDeclaredSource() {
        for (packs in listOf(emptyList(), listOf(BundledPack.BASE, BundledPack("base", "另一个包")))) {
            assertThrows(IllegalArgumentException::class.java) {
                PackStore.family(folder, packs, openAsset = { error("声明错误时不能读取 $it") })
            }
        }
    }

    @Test fun firstLaunchAddsAllThreeBelowExistingOverridesAndReopensOffline() {
        val existing = PackStore(folder)
        val before = existing.add(pack(local, "coffee", "手冲咖啡"))
        val library = family().open()
        assertEquals(listOf(local, base, drinks, western), library.order.enabled)
        assertEquals(before.packs.single(), library.packs.first())
        assertEquals("手冲咖啡", library.foods.getValue("shiyun:food/coffee").name)
        assertEquals("汉堡", library.foods.getValue("shiyun:food/burger").name)
        assertEquals(library.packs, PackStore(folder).open().packs)
    }

    @Test fun enabledAndDisabledCopiesWinByIdAndKeepTheirBackups() {
        val existing = PackStore(folder)
        existing.add(pack(drinks, "coffee", "冰咖啡"))
        existing.add(pack(base, "egg", "家常茶蛋"), position = null)
        val before = existing.add(pack(base, "egg", "五香茶蛋"))
        val opened = mutableListOf<String>()
        val library = PackStore.family(folder, openAsset = {
            opened += it
            assets.getValue(it).inputStream()
        }).open()
        assertEquals(listOf("packs/western.sypack"), opened)
        assertEquals(listOf(drinks, western), library.order.enabled)
        assertEquals("冰咖啡", library.foods.getValue("shiyun:food/coffee").name)
        assertEquals(before.disabled, library.disabled)
        assertEquals(before.previous, library.previous)
        assertFalse(library.defines("shiyun:food/egg"))
    }

    @Test fun aBrokenOrMislabeledLastAssetCannotPublishEvenTheFirstPackAndSettingsCanRetry() = runBlocking {
        val before = PackStore(folder).add(pack(local, "coffee", "自家咖啡"))
        val original = index.readText()
        val files = folder.list()!!.toSet()
        var attempt = 0
        val store = PackStore.family(folder, openAsset = { path ->
            if (path == "packs/western.sypack") {
                assertEquals(original, index.readText())
                when (++attempt) {
                    1 -> throw IOException("复制中断")
                    2 -> byteArrayOf(1).inputStream()
                    3 -> pack("@home/other", "tea", "奶茶").inputStream()
                    else -> assets.getValue(path).inputStream()
                }
            } else assets.getValue(path).inputStream()
        })
        val state = PackTransferState()
        repeat(3) {
            state.load(store)
            assertNotNull("第 $attempt 次错误不能标记为已交付", state.loadError)
            if (attempt == 3) assertTrue(state.loadError!!.contains(western))
            assertEquals(before.packs, state.library!!.packs)
            assertSame(state.library, store.snapshot())
            assertEquals(original, index.readText())
            assertEquals(files, folder.list()!!.toSet())
        }
        state.load(store)
        assertNull(state.loadError)
        assertEquals(listOf(local, base, drinks, western), state.library!!.order.enabled)
    }

    @Test fun failedIndexSwitchRemovesAllNewCopiesAndLeavesFirstRunPending() {
        var blocked = true
        val store = PackStore.family(folder, openAsset = { path ->
            if (blocked && path == "packs/western.sypack") assertTrue(index.mkdir())
            assets.getValue(path).inputStream()
        })
        assertThrows(PackError::class.java) { store.open() }
        assertTrue(store.published!!.installed.isEmpty())
        assertEquals(listOf(index), folder.listFiles()!!.toList())
        blocked = false
        assertTrue(index.delete())
        assertEquals(listOf(base, drinks, western), store.open().order.enabled)
    }

    @Test fun settingsRejectsAValidButUnrelatedPackageInsteadOfOfferingItAsTheBase() = runBlocking {
        val original = family().open()
        val files = folder.list()!!.toSet()
        val store = PackStore.family(folder, openAsset = { assets.getValue("packs/western.sypack").inputStream() })
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.previewBundled(store)
        assertTrue(state.page is PackPage.Failure)
        assertEquals(files, folder.list()!!.toSet())
        assertEquals(original.packs, state.library!!.packs)
    }

    @Test fun upgradingKeepsTheSinglePackUntilDrinksAndBaseAreConfirmedSeparately() = runBlocking {
        val old = PackStore(folder, bundled = { pack(base, "coffee", "旧咖啡", "1.2.0").inputStream() }).open()
        val original = index.readText()
        val opened = mutableListOf<String>()
        val store = PackStore.family(folder, openAsset = {
            opened += it
            assets.getValue(it).inputStream()
        })
        val state = PackTransferState()
        state.load(store)
        assertTrue(opened.isEmpty())
        assertEquals(old.packs, state.library!!.packs)
        assertEquals(original, index.readText())
        state.show()
        state.previewBundled(store, BundledPack.DRINKS_SOUPS)
        val drinksPreview = state.page as PackPage.Preview
        assertEquals(drinks, drinksPreview.review.pack.manifest.id)
        assertNull(drinksPreview.review.comparison)
        assertEquals(old.packs, store.open().packs)
        state.confirm(store, drinksPreview)
        assertSame("补包后留在列表继续换基础包", PackPage.ListPacks, state.page)
        assertEquals(listOf(drinks, base), state.library!!.order.enabled)
        state.previewBundled(store)
        val replacement = state.page as PackPage.Preview
        val comparison = checkNotNull(replacement.review.comparison)
        assertEquals(old.packs.single(), comparison.old)
        assertEquals(drinks, comparison.next.source("shiyun:food/coffee")!!.manifest.id)
        state.confirm(store, replacement)
        assertEquals(listOf("packs/drinks-soups.sypack", "packs/base.sypack"), opened)
        val offline = PackStore(folder).open()
        assertEquals(listOf(drinks, base), offline.order.enabled)
        assertEquals("咖啡", offline.foods.getValue("shiyun:food/coffee").name)
        assertEquals(old.packs.single().file, offline.previous.getValue(base))
    }

    @Test fun anOldMenuKeepsItsSourceButTheNewBasePointsToTheRightBundleForRecovery() {
        val old = PackStore(folder, bundled = { pack(base, "coffee", "咖啡", "1.2.0").inputStream() }).open()
        val menu = FamilyLobby().begin().menu
        val saved = menu.copy(dishes = menu.stock(library = old))
        val archive = temp.newFile()
        MenuArchive.write(archive.outputStream(), saved, old) { error("没有照片") }
        val received = MenuArchive.read(archive, emptyList()).menu
        assertTrue(old.drinksMigrationNote().orEmpty().contains("再替换基础包"))

        val store = family()
        val updated = store.add(assets.getValue("packs/base.sypack"))
        val disabled = store.add(assets.getValue("packs/drinks-soups.sypack"), position = null)
        for (library in listOf(updated, disabled)) {
            val hint = received.availability(library).missing.single().pack!!
            assertEquals(base, hint.id)
            assertEquals("1.2.0", hint.version)
            val note = library.drinksMigrationNote(fromMenu = true).orEmpty()
            assertTrue("补包页需要指明现在的包名：$note", "饮品与汤" in note)
            assertEquals(note, library.drinksMigrationNote())
            assertTrue(listOf("单杯豆浆", "咖啡", "鲜果燕麦酸奶杯", "胡辣汤", "紫菜蛋花汤").all { it in note })
            assertFalse("替换基础包" in note)
        }
        assertTrue("导入" in updated.drinksMigrationNote()!!)
        val enable = disabled.drinksMigrationNote()!!
        assertTrue("启用" in enable && "应用更改" in enable && "导入" !in enable)
        assertEquals(listOf(drinks), store.open().order.disabled)
        val restored = store.apply(disabled, disabled.order.place(drinks, 0))
        assertNull(restored.drinksMigrationNote())
        assertEquals(0, received.availability(restored).missingCount)
        assertNull(PackLibrary().drinksMigrationNote())
        assertTrue("饮品与汤" in PackLibrary().drinksMigrationNote(fromMenu = true)!!)
    }

    @Test fun reorderingDisablingAndRemovingAreStickyUntilOneChosenBundleIsRestored() = runBlocking {
        val initial = family()
        val current = initial.add(pack(local, "tea", "红茶"))
        val order = current.order.place(base, 0).place(drinks, null).remove(western)
        val arranged = initial.apply(current, order)
        val cold = PackStore.family(folder, openAsset = { error("重开不能自动恢复 $it") }).open()
        assertEquals(order, cold.order)
        assertEquals(arranged.installed, cold.installed)
        val store = family()
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.arrange(order.place(drinks, 0))
        state.previewBundled(store, BundledPack.WESTERN)
        assertSame(PackPage.ListPacks, state.page)
        state.arrange(order)
        state.previewBundled(store, BundledPack.WESTERN)
        val canceled = state.page as PackPage.Preview
        assertEquals(western, canceled.review.pack.manifest.id)
        state.dismiss(canceled)
        assertFalse(canceled.review.pack.file.exists())
        assertEquals(order, store.open().order)
        state.previewBundled(store, BundledPack.WESTERN)
        state.confirm(store, state.page as PackPage.Preview, position = null)
        assertEquals(listOf(western, drinks), state.library!!.order.disabled)
        assertEquals(order.enabled, state.library!!.order.enabled)
        state.previewBundled(store, BundledPack.DRINKS_SOUPS)
        state.confirm(store, state.page as PackPage.Preview)
        assertEquals(listOf(western, drinks), family().open().order.disabled)
    }

    @Test fun upgradingNeverRepairsAnIntentionalDisableOrUninstallOfTheOldSingleBundle() {
        val legacy = PackStore(folder, bundled = { pack(base, "coffee", "旧咖啡", "1.2.0").inputStream() })
        val original = legacy.open()
        fun upgraded() = PackStore.family(folder, openAsset = { error("升级不能自动安装 $it") }).open()
        val off = legacy.apply(original, original.order.place(base, null))
        assertEquals(off.order, upgraded().order)
        legacy.apply(off, off.order.remove(base))
        assertTrue(upgraded().installed.isEmpty())
    }

    @Test fun fillingAMenuGoesBackToThatMenuAndFileImportsStillOpenThePicker() = runBlocking {
        val store = family()
        val first = store.open()
        store.apply(first, first.order.remove(western))
        val state = PackTransferState()
        state.load(store)
        state.show(fromMenu = true)
        state.previewBundled(store, BundledPack.WESTERN)
        state.confirm(store, state.page as PackPage.Preview)
        assertNull(state.page)
        state.show()
        state.pick {}
        state.preview(store) { pack(local, "tea", "红茶").inputStream() }
        state.confirm(store, state.page as PackPage.Preview)
        assertSame(PackPage.Installed, state.page)
    }
}

class BundledLockTest {
    private val directory = mapOf("SHIYUN_PACK_DIR" to "locked")
    private fun lock(vararg keys: String): JSONObject {
        val packs = JSONObject()
        val foods = JSONArray()
        for (key in keys.reversed()) {
            val manifest = JSONObject().put("id", "@shiyun/$key").put("name", "菜单 $key")
            packs.put(key, JSONObject().put("manifest", manifest))
            foods.put(JSONObject().put("id", "dish" + foods.length()).put("pack", key))
        }
        return JSONObject().put("format", 1).put("packs", packs)
            .put("catalog", JSONObject().put("packs", JSONArray(keys.toList())).put("foods", foods))
    }

    @Test fun filesAndNamesFollowTheDeclarationEvenWithoutBase() {
        for (keys in listOf(listOf("new_dish-2", "base", "third", "fourth"), listOf("fourth", "new_dish-2"))) {
            val packs = officialPacks(lock(*keys.toTypedArray()), directory + ("SHIYUN_BASE_PACK" to "stale"))
            assertEquals(keys.map { "packs/$it.sypack" }, packs.map { it.bundle.path })
            assertEquals(keys.map { File("locked", "$it.sypack") }, packs.map { it.file })
            assertEquals(keys.map { "菜单 $it" }, packs.map { it.bundle.title })
            assertEquals(keys, packs.map { it.foods.single().getString("pack") })
        }
    }

    @Test fun aLegacyPathMayOverrideOneFileWhileNewKeysUseItsSiblings() {
        val env = mapOf("SHIYUN_BASE_PACK" to "old/test.sypack", "SHIYUN_WESTERN_PACK" to "override.sypack")
        val packs = officialPacks(lock("western", "new", "base"), env)
        assertEquals(listOf(File("override.sypack"), File("old/new.sypack"), File("old/test.sypack")),
            packs.map { it.file })
    }

    @Test fun onlyTheOldThreePackInvocationCanUseAnUndeclaredLock() {
        val old = lock("western", "drinks-soups", "base")
        old.getJSONObject("catalog").apply {
            remove("packs")
            getJSONArray("foods").getJSONObject(0).remove("pack")
        }
        val env = mapOf("SHIYUN_BASE_PACK" to "old/test.sypack", "SHIYUN_DRINKS_SOUPS_PACK" to "soup.sypack")
        val packs = officialPacks(old, env)
        assertEquals(listOf(File("old/test.sypack"), File("soup.sypack"), File("old/western.sypack")),
            packs.map { it.file })
        assertThrows(IllegalArgumentException::class.java) { officialPacks(old, directory) }
    }

    @Test fun rejectAmbiguousOrUnsafeListsBeforeResolvingFiles() {
        fun invalid(lock: JSONObject) {
            assertThrows(IllegalArgumentException::class.java) { officialPacks(lock, directory) }
        }
        invalid(lock())
        invalid(lock("new", "new"))
        for (bad in listOf("../escape", "COM1", "con", "lpt9", "a".repeat(61))) invalid(lock(bad))
        invalid(lock("new").put("format", true))
        invalid(lock("new").apply { getJSONObject("catalog").remove("packs") })
        invalid(lock("new").apply { getJSONObject("packs").put("extra", JSONObject()) })
        invalid(lock("new").apply { getJSONObject("packs").remove("new") })
        invalid(lock("new").apply {
            getJSONObject("packs").getJSONObject("new").getJSONObject("manifest").put("id", "@shiyun/other")
        })
        invalid(lock("new").apply { getJSONObject("catalog").getJSONArray("foods").getJSONObject(0).remove("pack") })
        invalid(lock("new", "other").apply {
            getJSONObject("catalog").getJSONArray("foods").getJSONObject(0).put("pack", "new")
        })
    }
}
