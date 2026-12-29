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
        assertEquals(original, saved.stock(library = defs).single { it.foodId == original.foodId })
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
