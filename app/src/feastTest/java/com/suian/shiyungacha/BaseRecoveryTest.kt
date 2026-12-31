package com.suian.shiyungacha

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class BaseRecoveryTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")
    private val soy = "shiyun:food/soy_milk"
    private val base = "@shiyun/base"
    private val local = "@home/tea"
    private val empty = MealMenu("one", Meal.BREAKFAST, "早上", categoriesFor(Meal.BREAKFAST))
    private val rules = TableRules(recent = true)

    private fun bytes(id: String, food: String, name: String): ByteArray {
        val data = ByteArrayOutputStream()
        ZipOutputStream(data).use { zip ->
            zip.putNextEntry(ZipEntry("manifest.json"))
            zip.write("""{"format":1,"id":"$id","name":"小店","version":"1.0.0","authors":["家人"]}""".toByteArray())
            zip.putNextEntry(ZipEntry(foodDirectory(food) + "food.json"))
            zip.write("""{"name":"$name","categories":["饮品"]}""".toByteArray())
        }
        return data.toByteArray()
    }

    private fun soyPack() = bytes(base, soy, "豆浆").inputStream()

    @Test fun aTableWithoutPacksMustNeverAskForLooseScreeningAssets() {
        val seat = OrderSeat(null, "饮品", "soy_milk", "我的热豆浆", "soy_milk")
        val state = FeastSession(FamilyMeals.empty)
        state.present(listOf(seat)) { false }
        assertEquals(listOf(DishCard.key(seat)), state.wall)
        assertEquals("我的热豆浆", DishCard.title(state.wall.single()))
        assertEquals(soy, DishCard.face(state.wall.single())!!.foodId)
        assertFalse(PackLibrary().defines(soy))
    }

    @Test fun failedFirstCopyKeepsOlderLibraryAndOffersRetryWithoutEatingTheSeed() = runBlocking {
        val initial = PackStore(folder)
        val before = initial.preview(bytes(local, "home:food/tea", "奶茶").inputStream()).use { initial.install(it) }
        val index = folder.resolve("index.json")
        val original = index.readText()
        var broken = true
        val store = PackStore(folder, bundled = {
            if (broken) throw IOException("空间不足")
            soyPack()
        })
        assertEquals(before.packs, store.snapshot()?.packs)
        val state = PackTransferState()
        state.load(store)
        assertNotNull(state.loadError)
        assertEquals(before.packs, state.library!!.packs)
        assertEquals(original, index.readText())
        val milk = empty.stock(emptyList(), library = state.library!!).single()
        val menu = empty.copy(dishes = listOf(milk))
        val ledger = MealLedger(File(temp.root, "milk.json"))
        val table = DiningTable.serve(ledger, menu, Combination(), rules, Quality.AUTO, library = store.snapshot())!!
        assertEquals(local, table.library!!.source(milk.foodId)!!.manifest.id)
        broken = false
        state.load(store)
        assertNull(state.loadError)
        assertEquals(listOf(local, base), state.library!!.order.enabled)
        assertSame(state.library, store.snapshot())
        assertEquals(before.packs, table.library!!.packs)
        assertEquals(table.state.wall, DiningTable.resume(ledger, menu, rules, Quality.AUTO, store.snapshot())!!.state.wall)
        val reopened = PackStore(folder, bundled = { error("已经交付，不应重新复制") }).open()
        assertEquals(state.library!!.order, reopened.order)
    }

    private fun sourceMenu(imported: Boolean, library: PackLibrary): MealMenu {
        val saved = empty.copy(dishes = listOf(MenuDish("soy_milk", "豆浆", "soy_milk", setOf("饮品"))))
        if (!imported) return saved
        val archive = temp.newFile()
        MenuArchive.write(archive.outputStream(), saved, library) { error("没有照片") }
        return MenuArchive.read(archive, emptyList()).menu.also { copy ->
            assertNotEquals("soy_milk", copy.dishes.single().id)
            assertNotEquals(saved.id, copy.id)
        }
    }

    private fun repick(before: MealMenu, library: PackLibrary): MealMenu {
        val lobby = FamilyLobby().save(before)
        val cleared = lobby.save(lobby.begin().pickDish(before.dishes.single(), library)!!.menu)
        val basket = MenuCodec.decode(MenuCodec.encode(cleared)).begin()
        assertTrue(basket.menu.dishes.isEmpty())
        val row = basket.menu.stock(emptyList(), library = library).single()
        return cleared.save(basket.pickDish(row, library)!!.menu).active!!
    }

    @Test fun afterSavingEmptyAndPickingAgainTheNewLocalRowCanReplaceTheOldOne() {
        val library = PackStore(folder, bundled = ::soyPack).open()
        val ledger = MealLedger(File(temp.root, "pending"))
        for (imported in listOf(false, true)) {
            val saved = sourceMenu(imported, library)
            val revised = repick(saved, library)
            val replacement = revised.dishes.single()
            assertNotEquals(saved.dishes.single().id, replacement.id)
            assertEquals(soy, replacement.foodId)
            for (rule in RepeatRule.entries) {
                val fresh = DiningTable.serve(ledger, saved, Combination(), rules, Quality.AUTO, library = library)!!
                val now = DiningTable.resume(ledger, revised, rules.copy(repeat = rule), Quality.AUTO, library)!!
                assertEquals(fresh.state.wall, now.state.wall)
                assertTrue("导入=$imported $rule", now.state.canSwap(0))
                assertTrue(now.swap(0))
                assertEquals(replacement.id, DishCard.id(now.state.wall.single()))
                assertFalse(now.state.canSwap(0))
                assertFalse(now.swap(0, true))
            }
            val other = MenuDish("home", "自制豆浆", photo = "mine.jpg")
            val both = revised.copy(dishes = revised.dishes + other)
            val now = DiningTable.resume(ledger, both, rules, Quality.AUTO, library)!!
            assertTrue(now.swap(0))
            assertEquals("mine.jpg", DishCard.photo(now.state.wall.single()))
        }
    }

    @Test fun newRowsDoNotInheritADifferentRowsSeatOrHistoryByNameOrByArt() {
        val library = PackStore(folder, bundled = ::soyPack).open()
        val source = sourceMenu(true, library)
        val old = source.dishes.single()
        val revised = repick(source, library)
        val soyNow = revised.dishes.single()
        val tea = MenuDish("tea", "红茶")
        val other = MenuDish("pen", "自制豆浆")
        val menu = revised.copy(dishes = listOf(soyNow, tea, other))
        val order = TableOrder(menu.id, menu.name, menu.meal, "", listOf(
            OrderSeat(null, "饮品", tea.id, tea.name),
            OrderSeat(null, "饮品", old.id, old.name, foodId = soy)))
        val recipe = Recipe(menu, Combination(), rules)
        assertEquals(listOf(soyNow.id, other.id), recipe.alternatives(order, 0, false))
        val file = File(temp.root, "recent")
        val ledger = MealLedger(file)
        assertTrue(ledger.replace(null, order))
        val stamp = ledger.confirm(order)!!
        val reopened = MealLedger(file)
        assertEquals(setOf(tea.id), reopened.recent(menu, rules))
        assertTrue(reopened.recent(menu.copy(id = "other"), rules).isEmpty())
        val changedArt = menu.copy(dishes = listOf(other.copy(id = old.id), tea))
        assertEquals(setOf(old.id, tea.id), reopened.recent(changedArt, rules))
        val lines = reopened.record(stamp)!!.original
        assertTrue(reopened.correct(stamp, listOf(lines[0], lines[1].copy(name = "改成豆花"))))
        assertEquals(setOf(tea.id), reopened.recent(changedArt, rules))
    }

    @Test fun restoringTheBundledFileUsesTheSameExplicitPreviewAfterRemovalOrUpdate() = runBlocking {
        val store = PackStore(folder, bundled = ::soyPack)
        val original = store.open()
        store.apply(original, original.order.remove(base))
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.previewBundled(store)
        val preview = state.page as PackPage.Preview
        assertTrue(state.library!!.installed.isEmpty())
        state.dismiss(preview)
        assertTrue(store.open().installed.isEmpty())
        state.previewBundled(store)
        state.confirm(store, state.page as PackPage.Preview)
        assertEquals(base, state.library!!.packs.single().manifest.id)
        state.dismiss(state.page!!)
        state.show()
        state.previewBundled(store)
        val again = state.page as PackPage.Preview
        assertNotNull(again.review.comparison)
        state.dismiss(again)
        assertTrue(store.open().previous.isEmpty())
    }
}
