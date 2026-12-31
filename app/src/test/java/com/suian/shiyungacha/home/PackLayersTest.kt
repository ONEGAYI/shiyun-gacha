package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlinx.coroutines.runBlocking

class PackLayersTest {
    @get:Rule val temp = TemporaryFolder()
    private val root get() = File(temp.root, "installed")
    private val egg = "farm:food/egg"
    private val dir = "assets/farm/food/egg/"
    private val picture = dir + "preview.webp"
    private val title = dir + "lettering.png"
    private val dish = dir + "food.json"
    private val plain = """{"name":"茶叶蛋"}"""
    private val base = """{"name":"老卤蛋","aliases":["卤蛋"],"categories":["蛋品"]}"""
    private var interrupted = false
    private fun store() = PackStore(root) { _, _ -> if (interrupted) throw IOException("读图被中断") }

    private fun pack(
        name: String, vararg assets: Pair<String, String>, version: String = "1.0.0", deps: String = "{}",
    ): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { out ->
            fun put(path: String, value: String) {
                out.putNextEntry(ZipEntry(path))
                out.write(value.encodeToByteArray())
                out.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"@home/$name","name":"$name","authors":["甲"],
                "version":"$version","dependencies":$deps}""")
            assets.forEach { (path, value) -> put(path, value) }
        }
        return bytes.toByteArray()
    }

    private fun PackStore.add(data: ByteArray) = preview(data.inputStream()).use { install(it) }

    @Test fun onlyTheFileWhichNeedsAnUnavailableDefinitionWaitsForIt() {
        val store = store()
        val supplement = pack("ink", title to "花字", "assets/home/food/tea/food.json" to """{"name":"茶"}""",
            deps = """{"@home/base":"1.2.10","@home/absent":"1.0.0"}""")
        val waiting = store.add(supplement)
        assertEquals("茶", waiting.foods.values.single().name)
        assertNull(waiting.provider(title))
        val low = store.add(pack("base", dish to base, version = "1.2.9"))
        assertEquals("老卤蛋", low.foods.getValue(egg).name)
        assertNull(low.provider(title))
        val high = store.add(pack("same_food", dish to plain))
        assertEquals("花字", high.bytes(title)!!.decodeToString())
        assertEquals("茶叶蛋", high.foods.getValue(egg).name)
        assertTrue(high.foods.getValue(egg).aliases.isEmpty())
        assertTrue(high.foods.getValue(egg).categories.isEmpty())
        assertEquals(listOf("@home/same_food", "@home/base"), high.candidates(dish).map { it.manifest.id })
    }

    @Test fun duplicateNamesDoNotMergeAndAReplacementForAPreinstalledIdDoesNotAddARow() {
        val fixed = Food("tea_egg", "茶叶蛋")
        val base = temp.baseDefinitions(listOf(fixed))
        val defs = store().add(pack("both", dish to plain, "assets/shiyun/food/egg/food.json" to plain)).inserting(base, 1)
        val menu = FamilyLobby().begin().menu
        val stock = menu.stock(library = defs)
        assertEquals(listOf(egg, "shiyun:food/egg"), stock.map { it.foodId })
        assertEquals(listOf("茶叶蛋", "茶叶蛋"), stock.map { it.name })
        assertEquals(listOf("both · farm:food/egg", "both · shiyun:food/egg"),
            stock.map { defs.pickerSource(it, sameName = true) })
        assertEquals("缺少餐品 · farm:food/egg", PackLibrary().pickerSource(stock.first(), true))
        assertTrue(menu.dishes.isEmpty())
        val original = MenuDish("old", "自家茶叶蛋", model = "tea_egg", groups = setOf("主食"))
        val saved = menu.copy(dishes = listOf(original))
        val available = saved.stock(library = defs)
        assertEquals(original, available.single { it.id == original.id })
        assertTrue(available.any { it.foodId == original.foodId && it.name == "茶叶蛋" })
    }

    @Test fun dragFollowsContentOnlyOnceWhenAListScrollsUnderTheFinger() {
        val drag = PackDrag()
        drag.begin(0, listOf(80, 80, 100, 80))
        drag.move(63f)
        assertEquals(1, drag.to)
        assertEquals(-80, drag.offset(1))
        drag.move(70f) // 手指不动，列表上滚 70 px，总位移只有 133 px
        assertEquals(2, drag.to)
        assertEquals(133, drag.offset(0))
        assertEquals(0, drag.offset(3))
        drag.finish()
        assertEquals(listOf(0, 0, 0, 0), (0..3).map(drag::offset))
        drag.begin(3, listOf(80, 80, 100, 80))
        drag.move(-220f)
        assertEquals(0, drag.to)
        assertEquals(80, drag.offset(2))
    }

    @Test fun disablingADamagedPackCannotCommitItButRemovingItCan() {
        val store = store()
        store.add(pack("lower", dish to base))
        val before = store.add(pack("upper", dish to plain))
        val index = root.resolve("index.json").readText()
        val bad = before.installed.getValue("@home/upper").file
        bad.writeBytes(byteArrayOf(1))

        val failure = assertThrows(PackError::class.java) {
            store.apply(before, before.order.place("@home/upper", null))
        }
        assertTrue(failure.message.orEmpty(), failure.message!!.contains("@home/upper"))
        assertSame(before, store.open())
        assertEquals(index, root.resolve("index.json").readText())
        assertTrue(bad.exists())
        val after = store.apply(before, before.order.remove("@home/upper"))
        assertEquals("老卤蛋", after.foods.getValue(egg).name)
        assertEquals(after.order, store().open().order)
        assertFalse(bad.exists())
    }

    @Test fun aBrokenDisabledCopyStopsImportReplacementAndRollbackBeforePublishing() {
        val store = store()
        val spare = pack("spare", dish to base)
        store.preview(spare.inputStream()).use { store.install(it, position = null) }
        store.add(pack("main", dish to base))
        val before = store.preview(pack("main", dish to plain).inputStream(), compareUpdates = true).use {
            store.install(it)
        }
        val index = root.resolve("index.json").readText()
        val files = root.list()!!.toSet()
        val spareFile = before.disabled.single().file
        spareFile.writeBytes(byteArrayOf(1))
        for (name in listOf("new", "main")) {
            store.preview(pack(name, dish to plain).inputStream(), compareUpdates = true).use {
                assertThrows(PackError::class.java) { store.install(it) }
            }
        }
        store.previewPrevious(before, "@home/main").use {
            assertThrows(PackError::class.java) { store.install(it) }
        }
        assertSame(before, store.open())
        assertEquals(index, root.resolve("index.json").readText())
        assertEquals(files, root.list()!!.toSet())
        spareFile.writeBytes(spare)
        // 两版互换前也要检查即将变成备份的当前版。
        val main = before.installed.getValue("@home/main").file
        val saved = main.readBytes()
        store.previewPrevious(before, "@home/main").use {
            main.writeBytes(byteArrayOf(2))
            assertThrows(PackError::class.java) { store.install(it) }
        }
        assertEquals(index, root.resolve("index.json").readText())
        main.writeBytes(saved)
        val back = store.previewPrevious(before, "@home/main").use { store.install(it) }
        assertEquals("老卤蛋", back.foods.getValue(egg).name)
        assertEquals(before.order, store().open().order)
    }

    @Test fun coldStartIsolatesBadCopiesWithoutRewritingTheIndexOrCollectingTheirBackups() {
        val store = store()
        val lower = store.add(pack("lower", dish to base))
        store.add(pack("upper", dish to plain))
        val current = store.preview(pack("upper", dish to base).inputStream(), compareUpdates = true).use {
            store.install(it)
        }
        val saved = current.previous.getValue("@home/upper")
        val broken = current.installed.getValue("@home/upper").file
        val disabled = store.preview(pack("spare").inputStream()).use { store.install(it, position = null) }
        val index = root.resolve("index.json").readText()
        broken.writeBytes(byteArrayOf(1))
        assertTrue(disabled.disabled.single().file.delete())

        val cold = store()
        val available = cold.open()
        assertEquals(lower.packs, available.packs)
        assertTrue(available.disabled.isEmpty())
        val damage = checkNotNull(available.damage)
        assertEquals(2, damage.failures.size)
        assertTrue(damage.failures.any { "upper（@home/upper）" in it })
        assertTrue(damage.failures.any { "@home/spare" in it })
        assertEquals(saved, damage.recoverable.single().file)
        assertEquals("老卤蛋", available.foods.getValue(egg).name)
        assertThrows(PackError::class.java) { cold.apply(available, available.order.place("@home/lower", null)) }
        assertThrows(PackError::class.java) { cold.add(pack("other", dish to plain)) }
        assertSame(available, cold.open())
        assertEquals(index, root.resolve("index.json").readText())
        assertArrayEquals(byteArrayOf(1), broken.readBytes())
        assertTrue(saved.exists())
    }

    @Test fun removingTheBadCopyNeedsAnExplicitApplyAndSavesThePreviousVersionDisabled() = runBlocking {
        val store = store()
        val original = pack("lower", dish to base)
        val lower = store.add(original).packs.single()
        val upper = store.add(pack("upper", dish to plain)).packs.first()
        val active = store.preview(pack("upper", dish to base).inputStream(), compareUpdates = true).use {
            store.install(it)
        }
        val broken = active.packs.first().file
        broken.writeBytes(byteArrayOf(1))
        val index = root.resolve("index.json").readText()

        val cold = store()
        val state = PackTransferState()
        state.load(cold)
        assertNull(state.loadError)
        val before = state.library!!
        assertEquals(listOf(upper), before.damage!!.recoverable)
        val cleanup = before.order.copy(removeDamaged = true).place("@home/lower", 0)
        state.show()
        state.arrange(cleanup)
        state.dismiss(PackPage.ListPacks)
        assertFalse(state.dirty)
        assertSame(before, cold.open())
        state.show()
        state.arrange(cleanup)
        lower.file.writeBytes(byteArrayOf(2))
        state.applyChanges(cold)
        assertTrue(state.applyError.orEmpty().contains("@home/lower"))
        assertSame(before, state.library)
        assertEquals(cleanup, state.order)
        assertEquals(index, root.resolve("index.json").readText())
        assertTrue(broken.exists() && upper.file.exists())

        lower.file.writeBytes(original)
        state.applyChanges(cold)
        assertNull(state.applyError)
        assertNull(state.library!!.damage)
        assertTrue(broken.exists())
        val restarted = store()
        val clean = restarted.open()
        assertFalse(broken.exists())
        assertEquals(listOf(lower), clean.packs)
        assertEquals(listOf(upper), clean.disabled)
        val restored = restarted.apply(clean, clean.order.place("@home/upper", 0))
        assertEquals("茶叶蛋", restored.foods.getValue(egg).name)
    }

    @Test fun firstRunWithOnlyABadLegacyCopyAllowsCleanupAndDoesNotLoseTheBundledDelivery() {
        assertTrue(root.mkdir())
        val broken = root.resolve("1800000000000-30000000-1111-2222-3333-444444444444.sypack")
        broken.writeBytes(byteArrayOf(1))
        val starter = pack("bundle", dish to plain)
        val store = PackStore(root, bundled = { starter.inputStream() })
        val partial = store.open()
        assertTrue(partial.installed.isEmpty())
        assertTrue(partial.damage!!.failures.single().contains(broken.name))
        assertEquals(listOf(broken), root.listFiles()!!.toList())

        val clean = store.apply(partial, partial.order.copy(removeDamaged = true))
        assertEquals(listOf("@home/bundle"), clean.order.enabled)
        assertSame(clean, store.open())
        val cold = PackStore(root, bundled = { error("交付应只进行一次") })
        assertEquals(clean.order, cold.open().order)
        assertFalse(broken.exists())

        // 已交付的唯一副本损坏时，不能自动补装，也不能因为没有正常包而失去移除入口。
        clean.packs.single().file.writeBytes(byteArrayOf(2))
        val retry = PackStore(root, bundled = { error("不应自动补装") })
        val failed = retry.open()
        assertTrue(failed.installed.isEmpty())
        assertNotNull(failed.damage)
        val empty = retry.apply(failed, failed.order.copy(removeDamaged = true))
        assertNull(empty.damage)
        assertTrue(empty.installed.isEmpty())
        assertEquals(empty.order, store().open().order)
        assertEquals(listOf("index.json"), root.list()!!.toList())
    }

    @Test fun failedValidationKeepsTheLastSnapshotAndItsIndexAcrossRestart() {
        val store = store()
        store.add(pack("lower", dish to base, picture to "小图"))
        val before = store.add(pack("upper", dish to plain))
        interrupted = true
        assertThrows(IOException::class.java) { store.apply(before, before.order.place("@home/upper", null)) }
        assertSame(before, store.open())
        interrupted = false
        val reopened = store().open()
        assertEquals(before.order, reopened.order)
        assertEquals("@home/upper", reopened.source(egg)!!.manifest.id)
        assertEquals("小图", reopened.preview(egg)!!.decodeToString())
    }

    @Test fun previewAndInspectorReportActualWholeFileWinnersAndUnrelatedMissingRequirements() {
        val store = store()
        val lower = store.add(pack("lower", dish to base, picture to "图", title to "旧字", version = "1.12.0"))
        store.preview(pack("upper", dish to plain, title to "新字",
            deps = """{"@home/lower":"1.9.12","@home/other":"2.0.0"}""").inputStream()).use { review ->
            val above = review.base.inserting(review.pack, 0)
            assertEquals(listOf("@home/other"), above.requirements(review.pack).filter { !it.met }.map { it.id })
            assertEquals(listOf("@home/lower"), above.trace(review.pack, title).replaces.map { it.manifest.id })
            assertEquals(mapOf(dish to "@home/upper", picture to "@home/lower", title to "@home/upper"),
                above.origins(egg).mapValues { it.value.manifest.id })
            val below = review.base.inserting(review.pack, 1)
            assertEquals("@home/lower", below.trace(review.pack, title).winner!!.manifest.id)
            assertTrue(below.trace(review.pack, title).replaces.isEmpty())
            assertEquals("旧字", below.bytes(title)!!.decodeToString())
            assertSame(lower, store.open())
        }
    }

    @Test fun aTextureWithoutAModelDoesNotMaskAWorkingPictureCard() {
        val texture = dir + "textures/egg.png"
        val store = store()
        store.add(pack("lake", dish to plain, picture to "图"))
        val active = store.add(pack("surface", texture to "纹理"))
        assertEquals("图", active.preview(egg)!!.decodeToString())
        assertNull(active.provider(texture))
        assertTrue(active.trace(active.packs.first(), texture).waiting!!.contains("model.tray"))
    }

    @Test fun cancellingEditsAndRetryingAnInterruptedApplyNeverExposeTheDraft() = runBlocking {
        val store = store()
        store.add(pack("lower", dish to base, picture to "小图"))
        val before = store.add(pack("upper", dish to plain))
        val state = PackTransferState()
        state.load(store)
        val off = before.order.place("@home/upper", null)
        state.show()
        state.arrange(off)
        assertSame(before, state.library)
        state.dismiss(PackPage.ListPacks)
        state.show()
        assertEquals(before.order, state.order)
        state.arrange(off)
        interrupted = true
        state.applyChanges(store)
        assertNotNull(state.applyError)
        assertSame(before, state.library)
        assertEquals(off, state.order)
        interrupted = false
        state.applyChanges(store)
        assertNull(state.applyError)
        assertEquals(off, state.library!!.order)
        assertEquals(off, store().open().order)
        state.pick {}
        state.preview(store) { byteArrayOf(1).inputStream() }
        val message = (state.page as PackPage.Failure).reason
        assertTrue(message, message.startsWith("ZIP 目录"))
    }
}
