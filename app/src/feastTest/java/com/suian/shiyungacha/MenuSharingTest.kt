package com.suian.shiyungacha

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class MenuSharingTest {
    @get:Rule val temp = TemporaryFolder()
    private val food = "home:food/rice"
    private val preview = byteArrayOf(6, 4)
    private val picture = byteArrayOf(2, 3, 7)
    private fun pack(version: String = "1.0.0"): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { zip ->
            zip.putNextEntry(ZipEntry("manifest.json"))
            zip.write("""{"format":1,"id":"@home/rice","name":"小馆","version":"$version","authors":["家人"]}""".toByteArray())
            zip.putNextEntry(ZipEntry("assets/home/food/rice/food.json"))
            zip.write("""{"name":"小碗饭"}""".toByteArray())
            zip.putNextEntry(ZipEntry("assets/home/food/rice/preview.webp"))
            zip.write(preview)
        }
        return bytes.toByteArray()
    }

    private fun store(folder: String) = PackStore(File(temp.root, folder)) { _, data -> assertArrayEquals(preview, data) }
    private fun ledger() = MealLedger(File(temp.root, "dining.json"))
    private val source = MealMenu("mine", Meal.LUNCH, "在家", listOf(MenuCategory("rice", "饭"), MenuCategory("side", "配菜")),
        listOf(MenuDish("local", "小碗饭", foodId = food, groups = setOf("rice")),
            MenuDish("hand", "小碗饭", photo = "local.jpg", groups = setOf("side"))),
        listOf(Combination("一人份", mapOf("rice" to 1, "side" to 1))), "一人份")

    private fun parcel(): MenuParcel {
        val sender = store("sender")
        val active = sender.preview(pack().inputStream()).use { sender.install(it) }
        val zip = temp.newFile()
        MenuArchive.write(zip.outputStream(), source, active) { assertEquals("local.jpg", it); picture }
        return MenuArchive.read(zip, emptyList())
    }

    @Test fun optionalPackInstallReturnsToTheExactPreviewAndDoesNotInstallAMenuOrPhotos() = runBlocking {
        val original = parcel()
        val menu = MenuTransferState()
        menu.pick(null) {}
        menu.preview({ it }) { original }
        val page = menu.page as TransferPage.Preview
        val packs = PackTransferState()
        val receiver = store("receiver")
        packs.load(receiver)
        assertEquals(1, page.parcel.menu.availability(packs.library!!).missingCount)
        packs.show(fromMenu = true)
        packs.pick {}
        packs.preview(receiver) { pack().inputStream() }
        packs.dismiss(packs.page!!)
        assertTrue(packs.library!!.packs.isEmpty())
        packs.pick {}
        packs.preview(receiver) { pack().inputStream() }
        packs.confirm(receiver, packs.page as PackPage.Preview)
        assertNull(packs.page)
        assertSame(page, menu.page)
        assertTrue(page.parcel.menu.availability(packs.library!!).ready)
        menu.dismiss(page)
        assertNull(menu.page)
        assertTrue(temp.root.listFiles()!!.none { it.extension == "jpg" })
    }

    @Test fun updatingAnExistingPackReturnsToTheSameMenuPreviewWithFreshHints() = runBlocking {
        val menu = MenuTransferState()
        menu.pick(null) {}
        menu.preview({ it }) { parcel() }
        val page = menu.page as TransferPage.Preview
        val receiver = store("receiver")
        receiver.preview(pack("0.9.0").inputStream()).use { receiver.install(it) }
        val packs = PackTransferState()
        packs.load(receiver)
        assertEquals(1, page.parcel.menu.availability(packs.library!!).differentCount)
        packs.show(fromMenu = true)
        packs.pick {}
        packs.preview(receiver) { pack().inputStream() }
        val review = packs.page as PackPage.Preview
        assertNotNull(review.review.comparison)
        packs.confirm(receiver, review, position = null)
        assertNull(packs.page)
        assertSame(page, menu.page)
        assertTrue(page.parcel.menu.availability(packs.library!!).ready)
        menu.dismiss(page)
        assertNull(menu.page)
        assertTrue(temp.root.listFiles()!!.none { it.extension == "jpg" })
    }

    @Test fun enablingAnInstalledPackFromMenuReturnsToPreviewInsteadOfAnotherEditor() = runBlocking {
        val incoming = parcel()
        val receiver = store("receiver")
        val disabled = receiver.preview(pack().inputStream()).use { receiver.install(it, position = null) }
        val packs = PackTransferState()
        packs.load(receiver)
        assertEquals(1, incoming.menu.availability(packs.library!!).missingCount)
        packs.show(fromMenu = true)
        packs.arrange(disabled.order.place("@home/rice", 0))
        packs.applyChanges(receiver)
        assertNull(packs.page)
        assertTrue(incoming.menu.availability(packs.library!!).ready)
        packs.show()
        assertFalse(packs.fromMenu)
        assertSame(PackPage.ListPacks, packs.page)
    }

    @Test fun independentMenuDrawsOfflineAndResumesTheSameSlotsWithArtWithoutTouchingTheOriginal() = runBlocking {
        val original = FamilyLobby().save(source)
        val route = MealPath(original)
        val first = DiningTable.serve(ledger(), source, source.defaultCombination, original.rules, Quality.AUTO)!!
        val old = first.state.wall.toList()
        val parcel = parcel()
        val prepared = route.previewImport(parcel.menu)
        assertEquals("在家（2）", prepared.name)
        val folder = temp.newFolder()
        var saved: MealPath? = null
        assertTrue(MenuFiles.installPhotos(folder, parcel.copy(menu = prepared), Dispatchers.Unconfined,
            { data, output -> output.write(data) }) { menu ->
            saved = route.importCopy(menu)
            saved != null
        })
        val restart = MenuCodec.decode(MenuCodec.encode(saved!!.lobby))
        val menu = restart.active!!
        assertNotEquals(source.id, menu.id)
        // 旧版两道同名菜只在菜单中消歧；之前已开出的桌仍使用原来的名字。
        val normalized = source.copy(dishes = listOf(source.dishes.first(), source.dishes.last().copy(name = "小碗饭（2）")))
        assertEquals(normalized, restart.choose(source.id).active)
        val local = menu.dishes.last().photo!!
        assertArrayEquals(picture, DishPhoto.resolve(folder, local)!!.readBytes())
        val none = store("receiver").open()
        val missing = DiningTable.serve(ledger(), menu, menu.defaultCombination, restart.rules, Quality.AUTO, library = none)!!
        val wall = missing.state.wall.toList()
        val seats = ledger().order(menu.id)!!.seats
        val rice = wall[seats.indexOfFirst { it.groupId == "rice" }]
        val side = wall[seats.indexOfFirst { it.groupId == "side" }]
        assertEquals(2, wall.size)
        assertEquals(menu.dishes.first().id, DishCard.id(rice))
        assertEquals(menu.dishes.last().id, DishCard.id(side))
        assertEquals(food, DishCard.face(rice)!!.foodId)
        assertEquals("小碗饭", DishCard.title(rice))
        assertNull(none.preview(food))
        assertNull(DishCard.face(side)!!.foodId)
        assertEquals(local, DishCard.photo(side))
        assertEquals("小碗饭（2）", DishCard.title(side))
        assertEquals(listOf("小碗饭", "小碗饭"), old.map(DishCard::title))
        val offline = DiningTable.resume(ledger(), menu, restart.rules, Quality.AUTO, library = none)!!
        assertEquals(wall, offline.state.wall)
        val receiver = store("receiver")
        receiver.preview(pack().inputStream()).use { receiver.install(it) }
        val restored = store("receiver").open()
        val back = DiningTable.resume(ledger(), menu, restart.rules, Quality.AUTO, library = restored)!!
        assertEquals(wall, back.state.wall)
        assertArrayEquals(preview, back.library!!.preview(food))
        assertEquals(2, menu.stock(emptyList(), library = restored).size)
        assertEquals(old, DiningTable.resume(ledger(), source, original.rules, Quality.AUTO, library = restored)!!.state.wall)
    }
}
