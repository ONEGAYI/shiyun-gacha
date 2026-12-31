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

    private fun assertOnlyInstalled(library: PackLibrary) {
        val saved = library.packs.single().file
        assertEquals("sypack", saved.extension)
        assertEquals(setOf(saved, File(root, "index.json")), root.listFiles()!!.toSet())
    }

    private fun sample(name: String = "面", preview: ByteArray? = null, key: String = "noodles",
                       register: Boolean = true, group: String = "主食"): ByteArray {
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
                """{"name":"$name","categories":["$group","未知"]}""".encodeToByteArray())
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
        store.preview(sample("同菜", key = "another").inputStream()).use { review ->
            assertEquals("同菜", review.pack.foods.getValue(id).name)
            assertEquals("面", store.open().foods.getValue(id).name)
        }
        for (rejected in listOf(first, sample("同包"),
                sample(preview = byteArrayOf(0), key = "bad", register = false))) {
            assertThrows(IOException::class.java) { store.preview(rejected.inputStream()).close() }
        }
        val offline = store().open()
        assertEquals(setOf(id), offline.foods.keys)
        assertEquals("面", offline.foods.getValue(id).name)
        assertArrayEquals(encoded, offline.preview(id))
        assertOnlyInstalled(offline)
    }

    @Test fun looseArtworkNeverBecomesADish() {
        val store = store()
        store.preview(sample(preview = encoded, register = false).inputStream()).use { store.install(it) }
        assertTrue(store.open().foods.isEmpty())
        assertNull(store.open().preview(id))
    }

    @Test fun interruptedFirstCommitCannotActivateAnOrphanAndOldInstallsStillOpen() {
        assertTrue(root.mkdir())
        val saved = File(root, "1800000000000-30000000-1111-2222-3333-444444444444.sypack")
        saved.writeBytes(sample())
        File(root, "pack-40000000-1111-2222-3333-444444444444.sypack")
            .writeBytes(sample(name = "未生效", key = "interrupted"))
        File(root, "index-1.part").writeText("{")
        val library = store().open()
        assertEquals(listOf("@home/noodles"), library.packs.map { it.manifest.id })
        assertEquals(listOf(saved), root.listFiles()!!.toList())
    }

    @Test fun theHighestDefinitionWinsAsAWholeButImagesComeFromTheirOwnFile() {
        val store = store()
        fun add(bytes: ByteArray) = store.preview(bytes.inputStream()).use(store::install)
        val original = add(sample())
        val withPicture = add(sample(key = "photo", preview = encoded, register = false))
        assertNull(original.preview(id))
        assertArrayEquals(encoded, withPicture.preview(id))
        val combined = add(sample(name = "拌面", key = "label"))
        assertEquals("拌面", combined.foods.values.single().name)
        assertEquals("@home/label", combined.source(id)!!.manifest.id)
        assertArrayEquals(encoded, combined.preview(id))
        assertEquals("面", withPicture.foods.values.single().name)
    }

    @Test fun onlyAppliedOrderSurvivesAndThePreviousViewCanFinishReading() {
        val store = store()
        store.preview(sample(preview = encoded).inputStream()).use { store.install(it) }
        store.preview(sample("另一碗", key = "second").inputStream()).use { store.install(it, position = 1) }
        val initial = store.preview(sample("面馆", key = "off").inputStream()).use {
            store.install(it, position = null)
        }
        assertEquals(listOf("@home/noodles", "@home/second"), initial.order.enabled)
        assertEquals(listOf("@home/off"), initial.order.disabled)
        assertEquals(initial.order, store().open().order)

        val moved = initial.order.place("@home/second", 0)
        assertEquals("另一碗", initial.arranged(moved).foods.getValue(id).name)
        assertSame(initial, store.open())
        val active = store.apply(initial, moved)
        assertEquals(moved, store().open().order)
        assertEquals("@home/second", active.source(id)!!.manifest.id)
        assertEquals("@home/noodles", active.provider(picture)!!.manifest.id)
        val removed = store.apply(active, moved.remove("@home/noodles"))
        assertNull(removed.preview(id))
        assertArrayEquals(encoded, active.preview(id))
        assertThrows(IOException::class.java) { store.apply(initial, initial.order) }
        assertEquals(removed.order, store().open().order)
        assertFalse(initial.source(id)!!.file.exists())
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
        assertOnlyInstalled(state.library!!)
    }

    @Test fun firstPickSurvivesMenuDraftPendingRedrawAndConfirmationAtEveryMeal() {
        val store = store()
        store.preview(sample().inputStream()).use { store.install(it) }
        val library = store().open().inserting(temp.baseDefinitions(), 1)
        assertNull(library.preview(id))
        val ledger = MealLedger(temp.newFolder().resolve("dining.json"))
        val handwritten = MenuDish("pen", "面", photo = "local.jpg")
        for (meal in Meal.entries) {
            val menu = FamilyLobby(meal = meal).begin().menu
            val stock = menu.stock(listOf(handwritten), library)
            assertTrue(menu.dishes.isEmpty())
            assertEquals(23, stock.size)
            assertEquals(handwritten, stock.single { it.isHandwritten })
            val selected = stock.single { it.foodId == id }
            assertFalse(selected.isHandwritten)
            assertNull(selected.model)
            assertNull(selected.photo)
            assertEquals(setOf("主食"), selected.groups)
            assertNotEquals(id, selected.id)
            val picked = EditBasket(menu, Combination()).pickDish(selected, library)!!
            val local = picked.menu.dishes.single()
            assertNotEquals(selected.id, local.id)
            val extra = picked.menu.categories.single { it.name == "未知" }.id
            assertEquals(setOf("主食", extra), local.groups)
            val draft = picked.pickDish(local, library)!!
            val original = draft.menu.stock(draft.looseDishes(), library).single { it.foodId == id }
            assertEquals(local, original)
            val saved = FamilyLobby(meal = meal).save(draft.pickDish(original, library)!!.menu)
            val reopened = MenuCodec.decode(MenuCodec.encode(saved)).active!!
            assertEquals(listOf(local), reopened.dishes)
            val table = DiningTable.serve(ledger, reopened, Combination(), saved.rules, Quality.AUTO)!!
            val wall = table.state.wall.single()
            assertEquals(local.id, DishCard.id(wall))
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

    @Test fun anOpenTableKeepsItsViewWhileRestoredMealsUseCurrentArtOrTheOriginalCard() {
        val store = store()
        fun add(bytes: ByteArray) = store.preview(bytes.inputStream()).use(store::install)
        add(sample("原面", encoded))
        val both = add(sample("招牌面", key = "upper"))
        val ledger = MealLedger(temp.root.resolve("meal.json"))
        val empty = FamilyLobby().begin().menu
        val dish = empty.stock(emptyList(), library = both).single()
        val saved = empty.copy(dishes = listOf(dish))
        val rules = TableRules()
        val table = DiningTable.serve(ledger, saved, Combination(), rules, Quality.AUTO, library = both)!!
        val wall = table.state.wall.single()
        val lower = store.apply(both, both.order.place("@home/upper", null))
        assertEquals("原面", lower.foods.getValue(id).name)
        assertArrayEquals(encoded, lower.preview(id))
        val none = store.apply(lower, lower.order.remove("@home/noodles"))
        assertNull(none.source(id))
        assertNull(none.preview(id))
        assertEquals(listOf(dish), saved.stock(emptyList(), library = none))
        assertArrayEquals(encoded, table.library!!.preview(id))
        assertEquals(wall, table.state.wall.single())
        val resumed = DiningTable.resume(ledger, saved, rules, Quality.AUTO, library = none)!!
        assertEquals(wall, resumed.state.wall.single())
        assertEquals("招牌面", DishCard.title(wall))
        assertEquals(id, DishCard.face(wall)!!.foodId)
        assertTrue(resumed.redraw())
        val again = add(sample("补齐", encoded))
        val ready = DiningTable.resume(ledger, saved, rules, Quality.AUTO, library = again)!!
        assertArrayEquals(encoded, ready.library!!.preview(id))
        assertEquals(wall, ready.state.wall.single())
        val stock = saved.stock(emptyList(), library = again)
        assertEquals(dish, stock.single { it.id == dish.id })
        assertEquals("补齐", stock.single { it.id != dish.id }.name)
        assertTrue(ready.confirm())
        assertEquals("招牌面", ledger.record(ready.stamp!!)!!.order!!.seats.single().name)
    }

    @Test fun failedOrInterruptedReplacementStillDrawsAndMenuSyncNeverRewritesOrders() {
        val first = store()
        val original = first.preview(sample("原面", encoded).inputStream()).use(first::install)
        val empty = FamilyLobby().begin().menu
        val picked = empty.stock(emptyList(), library = original).single()
        val saved = EditBasket(empty, Combination()).pickDish(picked, original)!!.menu
        val extra = saved.categories.single { it.name == "未知" }.id
        val plan = Combination("赶车", mapOf("主食" to 1))
        val file = File(temp.root, "dining.json")
        val ledger = MealLedger(file)
        val rules = TableRules()
        val history = DiningTable.serve(ledger, saved, plan, rules, Quality.AUTO, library = original)!!
        assertTrue(history.confirm())
        val oldMeal = ledger.record(history.stamp!!)!!
        val updated = sample("新面", group = "点心")
        assertThrows(PackError::class.java) {
            first.preview(sample("坏面", byteArrayOf(0)).inputStream(), compareUpdates = true)
        }
        File(root, "pack-interrupted.sypack").writeBytes(updated)
        File(root, "index-new.part").writeText("{")
        val cold = store()
        val offline = cold.open()
        assertEquals("原面", offline.foods.getValue(id).name)
        val opened = DiningTable.serve(ledger, saved, plan, rules, Quality.AUTO, library = offline)!!
        val pending = ledger.order(saved.id)!!
        assertArrayEquals(encoded, opened.library!!.preview(id))
        val changed = cold.preview(updated.inputStream(), compareUpdates = true).use(cold::install)
        val lobby = FamilyLobby().save(saved).followPacks(changed)
        val row = lobby.dishUpdates(changed).single()
        val synced = lobby.resolveDishUpdate(row, setOf("menu.category"))
        assertEquals(setOf("点心", extra), synced.active!!.dishes.single().groups)
        assertEquals("原面", synced.active!!.dishes.single().name)
        val after = MealLedger(file)
        val resumed = DiningTable.resume(after, synced.active!!, rules, Quality.AUTO, library = changed)!!
        assertEquals(opened.state.wall, resumed.state.wall)
        assertEquals("原面", DishCard.title(resumed.state.wall.single()))
        assertEquals(pending, after.order(saved.id))
        assertEquals(oldMeal, after.record(history.stamp!!))
        val restored = cold.previewPrevious(changed, "@home/noodles").use(cold::install)
        val rolled = synced.followPacks(restored).active!!
        assertEquals("原面", rolled.dishes.single().name)
        assertEquals(setOf("点心", extra), rolled.dishes.single().groups)
        assertEquals(pending, MealLedger(file).order(saved.id))
        assertEquals(oldMeal, MealLedger(file).record(history.stamp!!))
    }
}
