package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlinx.coroutines.runBlocking
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackMealTest {
    @get:Rule val temp = TemporaryFolder()
    private val root get() = File(temp.root, "packs")
    private val id = "home:food/noodles"
    private val picture = "assets/home/food/noodles/preview.webp"
    private val encoded = byteArrayOf(3, 1, 4)

    private fun store() = PackStore(root) { path, bytes ->
        if (path != picture || !bytes.contentEquals(encoded)) throw IOException("签面损坏")
    }

    private fun sample(name: String = "面", preview: ByteArray? = null, key: String = "noodles",
                       register: Boolean = true): ByteArray {
        val data = ByteArrayOutputStream()
        ZipOutputStream(data).use { zip ->
            fun add(path: String, bytes: ByteArray) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(bytes)
                zip.closeEntry()
            }
            add("manifest.json", """{"format":1,"id":"@home/$key","name":"面馆","version":"1.0.0","authors":["甲"]}"""
                .encodeToByteArray())
            if (register) add("assets/home/food/noodles/food.json",
                """{"name":"$name","categories":["主食","未知"]}""".encodeToByteArray())
            if (preview != null) add(picture, preview)
        }
        return data.toByteArray()
    }

    @Test fun previewIsPrivateCancellationOrBadInputNeverPublishesAndRestartNeedsNoOriginal() {
        val store = store()
        val first = sample(preview = encoded)
        store.preview(first.inputStream()).use { review ->
            assertEquals(setOf(id), review.pack.foods.keys)
            assertTrue(store.open().foods.isEmpty())
        }
        assertTrue(root.listFiles()!!.isEmpty())
        store.preview(first.inputStream()).use { store.install(it) }
        first.fill(0)
        for (rejected in listOf(first, sample("同包"), sample("同菜", key = "another"),
                sample(preview = byteArrayOf(0), key = "bad", register = false))) {
            assertThrows(IOException::class.java) { store.preview(rejected.inputStream()).close() }
        }
        val offline = store().open()
        assertEquals(setOf(id), offline.foods.keys)
        assertEquals("面", offline.foods.getValue(id).name)
        assertArrayEquals(encoded, offline.preview(id))
        assertEquals(1, root.listFiles()!!.size)
    }

    @Test fun looseArtworkNeverBecomesADish() {
        val store = store()
        store.preview(sample(preview = encoded, register = false).inputStream()).use { store.install(it) }
        assertTrue(store.open().foods.isEmpty())
        assertNull(store.open().preview(id))
    }

    @Test fun damagedStagingFileCannotReplaceTheReviewedSnapshotAtConfirmation() {
        val store = store()
        store.preview(sample().inputStream()).use { review ->
            review.pack.file.writeBytes(byteArrayOf(1))
            assertThrows(IOException::class.java) { store.install(review) }
        }
        assertTrue(root.listFiles()!!.isEmpty())
        assertTrue(store.open().foods.isEmpty())
    }

    @Test fun pickerCancelAndOldPreviewCannotCommitAStaleOrSecondInstall() = runBlocking {
        val state = PackTransferState()
        val store = store()
        state.show()
        state.pick {}
        state.cancelPick()
        state.preview(store) { error("取消后不能再读文件") }
        state.pick {}
        state.preview(store) { sample().inputStream() }
        val before = state.page as PackPage.Preview
        state.dismiss(before)
        assertTrue(root.listFiles()!!.isEmpty())
        state.pick {}
        state.preview(store) { sample("家常面", encoded).inputStream() }
        val latest = state.page as PackPage.Preview
        state.confirm(store, before)
        assertSame(latest, state.page)
        assertTrue(store.open().foods.isEmpty())
        state.confirm(store, latest)
        state.confirm(store, latest)
        assertTrue(state.page is PackPage.Installed)
        assertEquals("家常面", state.library!!.foods.getValue(id).name)
        assertEquals(1, root.listFiles()!!.size)
    }

    @Test fun firstPickSurvivesMenuDraftPendingRedrawAndConfirmationAtEveryMeal() {
        val store = store()
        store.preview(sample().inputStream()).use { store.install(it) }
        val library = store().open()
        assertNull(library.preview(id))
        val models = FamilyMeals.pickerCatalog
        val ledger = MealLedger(temp.newFolder().resolve("dining.json"))
        val handwritten = MenuDish("pen", "面", photo = "local.jpg")
        for (meal in Meal.entries) {
            val menu = FamilyLobby(meal = meal).begin().menu
            val stock = menu.stock(models, listOf(handwritten), library)
            assertTrue(menu.dishes.isEmpty())
            assertEquals(23, stock.size)
            assertEquals(handwritten, stock.single { it.isHandwritten })
            val selected = stock.single { it.foodId == id }
            assertFalse(selected.isHandwritten)
            assertNull(selected.model)
            assertNull(selected.photo)
            assertEquals(setOf("主食"), selected.groups)
            assertNotEquals(id, selected.id)
            val picked = EditBasket(menu, Combination()).toggleDish(selected)
            val draft = picked.toggleDish(selected)
            val original = draft.menu.stock(models, draft.looseDishes(), library).single { it.foodId == id }
            assertEquals(selected, original)
            val saved = FamilyLobby(meal = meal).save(draft.toggleDish(original).menu)
            val reopened = MenuCodec.decode(MenuCodec.encode(saved)).active!!
            assertEquals(listOf(selected), reopened.dishes)
            val table = DiningTable.serve(ledger, reopened, Combination(), saved.rules, Quality.AUTO)!!
            val wall = table.state.wall.single()
            assertEquals(selected.id, DishCard.id(wall))
            assertEquals("面", DishCard.title(wall))
            assertEquals(id, DishCard.face(wall)!!.foodId)
            assertNull(DishCard.photo(wall))
            assertTrue(table.redraw())
            assertEquals(listOf(wall), table.state.wall)
            val resumed = DiningTable.resume(ledger, reopened, saved.rules, Quality.AUTO)!!
            assertEquals(listOf(wall), resumed.state.wall)
            assertTrue(resumed.confirm())
            assertEquals(id, ledger.record(resumed.stamp!!)!!.order!!.seats.single().foodId)
        }
    }
}
