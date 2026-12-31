package com.suian.shiyungacha

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.InputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.junit.Assert.*
import org.junit.Assume.assumeNotNull
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.experimental.categories.Category
import org.junit.rules.TemporaryFolder

/** 用真实市场目录与单菜验收市场；普通资源包由用例自行构造，发行不需要整包输入。 */
@Category(BakedAssets::class)
class MarketReleaseTest {
    @get:Rule val temp = TemporaryFolder()
    private val packs get() = temp.root.resolve("packs")
    private lateinit var release: File
    private val coffee = "shiyun:food/coffee"
    private val soy = "shiyun:food/soy_milk"
    private val egg = "shiyun:food/egg"
    private val burger = "shiyun:food/burger"
    private val featured = mapOf(
        "buns" to "鲜肉包", "huajuan" to "葱香花卷", "steamed_rice" to "白米饭", "egg_fried_rice" to "蛋炒饭",
        "pork_chow_mein" to "肉丝炒面", "pepper_pork" to "青椒肉丝", "kung_pao_chicken" to "宫保鸡丁",
        "steamed_bass" to "清蒸鲈鱼", "stir_fried_broccoli" to "清炒西兰花", "egg" to "茶叶蛋",
        "tomato_eggs" to "番茄炒蛋", "homestyle_tofu" to "家常豆腐", "burger" to "汉堡",
        "congee" to "皮蛋瘦肉粥", "seaweed_egg_soup" to "紫菜蛋花汤", "soy_milk" to "豆浆",
    ).mapKeys { "shiyun:food/${it.key}" }

    private fun input(variable: String): File {
        val path = System.getenv(variable)
        assumeNotNull(path)
        return File(path!!)
    }

    @Before fun locateRelease() {
        release = System.getenv("SHIYUN_MARKET_ASSETS")?.let(::File) ?: input("SHIYUN_MARKET_DIR")
    }

    // 即使联调目录有整套单包，模拟的 APK 也绝不能替用户提供未精选的包。
    private fun asset(path: String): InputStream {
        val name = path.removePrefix("market/")
        assertEquals("market/$name", path)
        assertTrue(path, name == "shiyun-index.json" ||
            name.startsWith("thumb-") && name.endsWith(".webp") ||
            featured.keys.any { name == "dish-${it.substringAfter('/')}-1.0.0.sypack" })
        return release.resolve(name).inputStream()
    }

    // 桌面 JVM 用生产读包器和模型校验，只有 Android ImageDecoder 不在这里运行。
    private fun store(): PackStore = PackStore.marketFamily(packs, ::asset) { _, _ -> }
    private fun feed(): MarketFeed = MarketRepository(temp.root.resolve("sources"), ::asset,
        MarketFetch { url, _ -> throw AssertionError("断网场景不应发起请求：$url") })

    private fun localPack(id: String, vararg files: Pair<String, ByteArray>): ByteArray {
        val archive = ByteArrayOutputStream()
        ZipOutputStream(archive).use { out ->
            out.putNextEntry(ZipEntry("manifest.json"))
            out.write("""{"format":1,"id":"$id","name":"家藏","version":"1.2.0","authors":["家人"]}""".toByteArray())
            for ((path, bytes) in files) {
                out.putNextEntry(ZipEntry(path))
                out.write(bytes)
            }
        }
        return archive.toByteArray()
    }

    private fun ledger() = MealLedger(temp.root.resolve("dining.json"), now = { 1_800_000_000_000L })

    @Test fun firstInstallHasAllPreviewsButOnlyTheSixteenFeaturedDishes() {
        val repository = feed()
        val catalog = repository.sources().single()
        assertTrue(catalog.official)
        assertEquals(4L, catalog.revision)
        assertEquals(136, catalog.foods.size)
        assertEquals(136, catalog.foods.map { it.id }.toSet().size)
        assertEquals(setOf(
            "早点与街头小吃", "米饭与饭团", "粉面、饺子与馄饨", "家常肉菜", "鱼虾水产",
            "时蔬小炒", "蛋与豆腐", "汉堡与快餐", "粥与汤", "饮品与甜点",
            "火锅与麻辣烫", "烧烤与夜宵", "西式正餐",
            "日韩料理", "凉菜与卤味", "面包与烘焙", "水果与轻食",
        ), catalog.foods.map { it.theme }.toSet())
        assertEquals(featured, catalog.foods.filter { it.featured }.associate { it.id to it.name })
        for (item in catalog.foods) {
            val file = release.resolve(item.preview.substringAfterLast('/'))
            assertArrayEquals(item.id, file.readBytes(), repository.preview(catalog, item))
        }

        val first = store()
        val library = first.open()
        assertTrue(library.installed.isEmpty())
        assertEquals(featured, library.foods.mapValues { it.value.name })
        assertEquals(featured.keys, library.market.keys)
        val picker = MarketPicker(MarketView(listOf(catalog), library.market))
        for (name in listOf("珍珠奶茶", "重庆小面", "咖喱鸡排饭", "九宫格火锅", "羊肉串", "披萨",
            "石锅拌饭", "夫妻肺片", "蛋挞", "水果拼盘")) {
            val row = picker.shown(MarketTab.BROWSE, name).single { it.item?.name == name }
            assertFalse(name, row.offline)
            assertNotNull(name, row.offer)
        }
        for ((id, installed) in library.market) {
            assertEquals(catalog.subscriptionId, installed.subscriptionId)
            assertTrue(installed.enabled)
            assertNotNull(id, library.tray(id))
        }
        val empty = FamilyLobby().followPacks(library).begin().menu
        assertTrue(empty.dishes.isEmpty())
        assertEquals(featured.keys, empty.stock(library = library).map { it.foodId }.toSet())

        val off = first.editMarket(library, egg, MarketEdit.DISABLE)
        first.editMarket(off, burger, MarketEdit.REMOVE)
        val cold = store().open()
        assertEquals(featured.keys - egg - burger, cold.foods.keys)
        assertFalse(cold.market.getValue(egg).enabled)
        assertFalse(burger in cold.market)
    }

    // 餐品的来源提示可刷新；单品身份、借用的外观、手写菜、草稿和已开出的桌都不能跟着改。
    private fun saveBreakfast(library: PackLibrary): (PackLibrary) -> Unit {
        val plan = Combination("上班", mapOf("蛋品" to 1, "饮品" to 1), budgetFen = 700L)
        val iced = DishVariant("iced", setOf("shiyun:tag/cold"), priceFen = 500L)
        val dishes = listOf(
            MenuDish("mine", "自家茶蛋", "tea_egg", setOf("蛋品"), priceFen = 150L),
            MenuDish("latte", "楼下拿铁", groups = setOf("饮品"), foodId = coffee, adoption = DishAdoption(),
                priceFen = 600L, variants = listOf(iced), defaultVariantId = iced.id),
            MenuDish("pen", "咖啡", photo = "my-cup.jpg"),
        )
        val menu = MealMenu("morning", Meal.BREAKFAST, "早饭", categoriesFor(Meal.BREAKFAST),
            dishes, listOf(plan), plan.name).followPacks(library)
        val rules = TableRules(recent = true)
        var saved = MenuCodec.encode(FamilyLobby(rules = rules).save(menu)
            .edit(EditBasket(menu, plan, writing = "周末再加一份")))
        val book = ledger()
        fun serve() = DiningTable.serve(book, menu, plan, rules, Quality.AUTO, library = library)!!
        val past = serve()
        assertTrue(past.confirm(actualFen = 620L))
        val record = book.record(past.stamp!!)!!
        val wall = serve().state.wall
        val order = book.order(menu.id)!!
        assertEquals(listOf(egg, coffee), order.seats.map { it.foodId })
        assertEquals(650L, order.estimatedFen)
        fun MealMenu.withoutHints() = copy(dishes = this.dishes.map { it.copy(reference = null) })
        return { current ->
            saved = MenuCodec.encode(MenuCodec.decode(saved).followPacks(current))
            val reopened = MenuCodec.decode(saved)
            val active = reopened.active!!
            assertEquals(menu.withoutHints(), active.withoutHints())
            val latte = active.dishes.single { it.id == "latte" }
            assertEquals(current.source(coffee)!!.manifest.id, latte.reference?.source?.id)
            assertEquals("周末再加一份", reopened.drafts.getValue(menu.id).writing)
            assertTrue(active.availability(current).ready)
            assertTrue(reopened.dishUpdates(current).isEmpty())
            val cold = ledger()
            assertEquals(record, cold.record(past.stamp!!))
            assertEquals(setOf("mine", "latte"), cold.recent(active, reopened.rules))
            assertEquals(order, cold.order(menu.id))
            val table = DiningTable.resume(cold, active, reopened.rules, reopened.quality, current)!!
            assertEquals(wall, table.state.wall)
            assertEquals(order.seats, Recipe(active, active.defaultCombination, reopened.rules).draw()!!.seats)
        }
    }

    @Test fun existingLocalPacksKeepTheirPriorityAndNeverBecomeMarketInstalls() {
        fun definition(id: String, title: String) =
            foodDirectory(id) + "food.json" to """{"name":"$title"}""".toByteArray()
        val base = "@shiyun/base"
        val whole = localPack(base, definition(egg, "茶叶蛋"), definition(coffee, "手冲咖啡"))
        val regular = PackStore(packs, bundled = { whole.inputStream() }) { _, _ -> }
        val top = localPack("@home/cafe", definition(coffee, "家里的咖啡"))
        regular.preview(top.inputStream()).use { regular.install(it) }
        val quiet = localPack("@home/takeout", definition(soy, "外卖豆浆"))
        val before = regular.preview(quiet.inputStream()).use { regular.install(it, position = null) }
        val checkBreakfast = saveBreakfast(before)
        val phone = store()
        val current = phone.open()
        assertEquals(featured, current.market.mapValues { it.value.name })
        assertEquals(before.order, current.order)
        assertEquals(before.installed, current.installed)
        assertEquals("家里的咖啡", current.foods.getValue(coffee).name)
        assertEquals("豆浆", current.foods.getValue(soy).name)
        assertEquals(before.source(egg), current.source(egg))
        assertFalse(coffee in current.market)
        checkBreakfast(current)

        val removed = phone.editMarket(current, egg, MarketEdit.REMOVE)
        assertEquals(before.source(egg), removed.source(egg))
        assertEquals(before.order, removed.order)
        val reordered = phone.apply(removed, removed.order.place(base, 0))
        assertEquals("手冲咖啡", reordered.foods.getValue(coffee).name)
        val cold = store().open()
        assertEquals(reordered.order, cold.order)
        assertEquals(before.installed, cold.installed)
        assertEquals(featured.keys - egg, cold.market.keys)
        checkBreakfast(cold)
    }

    @Test fun aLocalIndexWithNoRemainingPacksStillGetsTheFirstSelectionOnce() {
        val regular = PackStore(packs) { _, _ -> }
        regular.apply(regular.open(), PackOrder(emptyList(), emptyList()))
        val phone = store()
        val initial = phone.open()
        assertEquals(featured.keys, initial.market.keys)
        phone.editMarket(initial, soy, MarketEdit.REMOVE)
        assertEquals(featured.keys - soy, store().open().market.keys)
    }

    private fun importOffline(file: File, revision: Long): MarketFeed {
        val initial = feed()
        val official = initial.sources().single()
        val candidate = file.inputStream().use(initial::inspectZip)
        assertEquals(official.subscriptionId, candidate.subscriptionId)
        assertEquals(revision, candidate.revision)
        assertEquals(official, initial.sources().single())
        initial.subscribe(candidate)
        return feed().also { reopened ->
            val source = reopened.sources().single()
            assertTrue(source.offline)
            assertEquals(candidate.subscriptionId, source.subscriptionId)
            assertEquals(candidate.foods, source.foods)
        }
    }

    private fun MarketFeed.installOne(phone: PackStore, item: MarketItem): PackLibrary {
        val download = download(sources().single(), item)
        return try {
            phone.commitMarket(phone.open(), listOf(download))
        } finally {
            download.file.delete()
        }
    }

    private fun MarketFeed.installCoffee(phone: PackStore, batch: MarketBatch): PackLibrary {
        assertEquals(listOf(coffee), batch.items.map { it.id })
        assertEquals(0L, batch.onlineBytes)
        return installOne(phone, batch.items.single())
    }

    @Test fun damagedPrivateDishDoesNotBlockTheSavedTableAndCanBeRepairedFromTheApk() {
        val first = store().open()
        val menu = FamilyLobby().begin().menu.copy(dishes = listOf(MenuDish("mine", "自家茶蛋", "tea_egg")))
        val wall = DiningTable.serve(ledger(), menu, Combination(), TableRules(), Quality.AUTO, library = first)!!
            .state.wall
        // 以另一份完整单菜替换测试私有副本：ZIP 本身可读，但不能作为茶叶蛋冒用。
        val copy = first.source(egg)!!.file
        assertEquals(packs.canonicalFile, copy.canonicalFile.parentFile)
        copy.writeBytes(first.source(soy)!!.file.readBytes())
        val phone = store()
        val damaged = phone.open()
        assertTrue(damaged.damage!!.failures.single().contains(egg))
        assertEquals(first.foods - egg, damaged.foods)
        assertEquals(setOf(egg), menu.availability(damaged).missingIds)
        fun resume(current: PackLibrary) =
            DiningTable.resume(ledger(), menu, TableRules(), Quality.AUTO, current)!!.state.wall
        assertEquals(wall, resume(damaged))

        val cleaned = phone.apply(damaged, damaged.order.copy(removeDamaged = true))
        assertNull(cleaned.damage)
        assertNull(cleaned.tray(egg))
        val repository = feed()
        repository.installOne(phone, repository.sources().single().foods.single { it.id == egg })
        val repaired = store().open()
        assertEquals(first.market, repaired.market)
        assertNotNull(repaired.tray(egg))
        assertEquals(wall, resume(repaired))
    }

    @Test fun sharedMenuCanDrawBeforeFillingAndOnlyTheChosenMissingDishReturnsToItsSeat() {
        val archive = input("SHIYUN_MARKET_DIR").resolve("shiyun-offline.zip")
        val phone = store()
        val first = phone.open()
        val ramen = "shiyun:food/ramen"
        val source = MealMenu("sender", Meal.BREAKFAST, "楼下", categoriesFor(Meal.BREAKFAST), listOf(
            MenuDish("cup", "楼下拿铁", foodId = coffee, groups = setOf("饮品")),
            MenuDish("side", "茶叶蛋", "tea_egg"), MenuDish("bowl", "拉面", foodId = ramen),
        ))
        val zip = temp.newFile()
        MenuArchive.write(zip.outputStream(), source, PackLibrary()) { error("没有照片") }
        val menu = MenuArchive.read(zip, emptyList()).menu
        val missing = menu.availability(first).missingIds
        assertEquals(setOf(coffee, ramen), missing)
        val plan = Combination(counts = mapOf("饮品" to 1))
        val saved = MenuCodec.encode(FamilyLobby().save(menu))
        val table = DiningTable.serve(ledger(), menu, plan, TableRules(), Quality.AUTO, library = first)!!
        val key = table.state.wall.single()
        assertEquals(DishCard.Face("楼下拿铁", menu.dishes.first().id, foodId = coffee), DishCard.face(key))
        assertNull(first.tray(coffee))

        val offline = importOffline(archive, 4L)
        val picker = MarketPicker(MarketView(offline.sources(), first.market, missing))
        assertEquals(missing, picker.missing.map { it.id }.toSet())
        assertEquals(first.market, phone.open().market)
        offline.installCoffee(phone, MarketBatch(picker.missing, setOf(coffee)))
        val cold = store().open()
        assertEquals(first.market.keys + coffee, cold.market.keys)
        assertEquals(setOf(ramen), menu.availability(cold).missingIds)
        val home = MenuCodec.decode(saved).followPacks(cold)
        val resumed = DiningTable.resume(ledger(), home.active!!, home.rules, home.quality, cold)!!
        assertEquals(key, resumed.state.wall.single())
        assertNotNull(resumed.library!!.tray(coffee))
        assertEquals(menu.dishes.map { it.id }, home.active!!.dishes.map { it.id })
    }

    @Test fun coffeeInstallAndUpdateKeepPersonalInkAndRollBackOffline() {
        val archive = input("SHIYUN_MARKET_DIR").resolve("shiyun-offline.zip")
        val update = input("SHIYUN_MARKET_UPDATE_ZIP")
        val phone = store()
        val first = phone.open()
        val downloads = importOffline(archive, 4L)
        val shelf = MarketPicker(MarketView(downloads.sources(), first.market)).shown(MarketTab.BROWSE, "拿铁")
        val installed = downloads.installCoffee(phone, MarketBatch(shelf, setOf(coffee)))
        assertEquals(featured.keys + coffee, installed.market.keys)
        assertEquals("1.0.0", installed.market.getValue(coffee).version)
        assertNotNull(installed.tray(coffee))
        val inkId = "@home/coffee-ink"
        val inkPath = foodDirectory(coffee) + "lettering.png"
        // 借用另一道菜的完整 PNG 作可辨别的覆盖标记，不改原包。
        val ink = first.lettering(egg)!!
        val overlay = localPack(inkId, inkPath to ink)
        val local = phone.preview(overlay.inputStream()).use { phone.install(it) }
        assertEquals(listOf(inkId), local.order.enabled)
        assertEquals(installed.market, local.market)
        val checkBreakfast = saveBreakfast(local)
        checkBreakfast(local)
        val offline = importOffline(update, 5L)
        val updates = MarketPicker(MarketView(offline.sources(), local.market)).updates
        assertEquals(coffee, updates.single().id)
        val batch = MarketBatch(updates, local.market.keys)
        val item = batch.items.single()
        assertEquals("1.0.1", item.version)

        val interrupted = offline.download(offline.sources().single(), item)
        try {
            val partial = temp.newFile()
            partial.writeBytes(interrupted.file.readBytes().copyOf(1024))
            assertThrows(PackError::class.java) {
                phone.commitMarket(local, listOf(interrupted.copy(file = partial)))
            }
        } finally {
            interrupted.file.delete()
        }
        assertEquals(local.market, store().open().market)
        checkBreakfast(phone.open())

        val changed = offline.installCoffee(phone, batch)
        assertEquals(local.market - coffee, changed.market - coffee)
        assertEquals(local.foods - coffee, changed.foods - coffee)
        assertEquals(local.order, changed.order)
        assertEquals(local.installed, changed.installed)
        assertEquals(local.source(soy), changed.source(soy))
        assertEquals(item.packId, changed.source(coffee)!!.manifest.id)
        assertEquals(item.version, changed.market.getValue(coffee).version)
        assertEquals(item.description, changed.foods.getValue(coffee).description)
        assertNotEquals(local.foods.getValue(coffee).description, item.description)
        assertEquals(changed.source(coffee), changed.provider(foodDirectory(coffee) + "model.tray"))
        assertNotNull(local.tray(coffee))

        val restarted = store()
        val cold = restarted.open()
        assertEquals(changed.market, cold.market)
        assertTrue(cold.market.getValue(coffee).canRollback)
        assertNotNull(cold.tray(coffee))
        assertEquals(inkId, cold.provider(inkPath)!!.manifest.id)
        assertArrayEquals(ink, cold.lettering(coffee))
        assertNull(cold.lettering(coffee, "楼下拿铁"))
        checkBreakfast(cold)
        restarted.editMarket(cold, coffee, MarketEdit.ROLLBACK)
        val restored = store().open()
        assertEquals(local.source(coffee), restored.source(coffee))
        assertEquals(local.market.getValue(coffee).version, restored.market.getValue(coffee).version)
        assertEquals(local.foods, restored.foods)
        assertArrayEquals(ink, restored.lettering(coffee))
        checkBreakfast(restored)
    }
}
