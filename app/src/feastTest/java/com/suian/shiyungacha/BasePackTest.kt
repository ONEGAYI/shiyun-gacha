package com.suian.shiyungacha

import java.io.ByteArrayOutputStream
import java.io.File
import java.io.FileNotFoundException
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream
import org.junit.Assert.*
import org.junit.Assume.assumeNotNull
import org.junit.Rule
import org.junit.Test
import org.junit.experimental.categories.Category
import org.junit.rules.TemporaryFolder

class BasePackTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")
    private val egg = "shiyun:food/egg"
    private val base = "@shiyun/base"

    private fun sample(id: String = base, name: String = "茶叶蛋"): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { out ->
            out.putNextEntry(ZipEntry("manifest.json"))
            out.write("""{"format":1,"id":"$id","name":"小铺","version":"1.0.0","authors":["我"]}""".toByteArray())
            out.putNextEntry(ZipEntry("assets/shiyun/food/egg/food.json"))
            out.write("""{"name":"$name","categories":["蛋品"]}""".toByteArray())
        }
        return bytes.toByteArray()
    }

    private fun seeded(bytes: ByteArray = sample()) = PackStore(folder, bundled = { bytes.inputStream() })
    private fun PackStore.install(bytes: ByteArray) =
        preview(bytes.inputStream(), compareUpdates = true).use { install(it) }

    @Test fun firstLaunchAppendsTheBundleBelowEarlierImportsAndPublishesItsRealPrivateFile() {
        PackStore(folder).install(sample("@home/top", "家常茶蛋"))
        val current = seeded().open()
        assertEquals(listOf("@home/top", base), current.order.enabled)
        assertEquals("家常茶蛋", current.foods.getValue(egg).name)
        val pack = current.installed.getValue(base)
        assertEquals(folder, pack.file.parentFile)
        assertEquals(pack, PackArchive.read(pack.file))
        assertEquals(listOf(pack), current.trace(current.packs.first(), foodDirectory(egg) + "food.json").replaces)
        assertEquals(current.order, seeded(byteArrayOf()).open().order)
    }

    @Test fun disablingUpdatingRollingBackAndUninstallingSurviveColdStartEvenWithTheSameBundle() {
        val store = seeded()
        val first = store.open()
        val dish = MenuDish("old", "我家的蛋", "tea_egg")
        val menu = FamilyLobby().begin().menu.copy(dishes = listOf(dish))
        val off = store.apply(first, first.order.place(base, null))
        assertFalse(off.defines(egg))
        assertEquals(1, menu.availability(off).missingCount)
        assertEquals(listOf(dish), menu.stock(emptyList(), library = off))
        assertEquals(off.order, seeded().open().order)
        val next = store.install(sample(name = "五香蛋"))
        assertEquals(off.order, next.order)
        assertEquals(first.packs.single().file, next.previous.getValue(base))
        val cold = seeded()
        val updated = cold.open()
        assertEquals("五香蛋", updated.disabled.single().foods.getValue(egg).name)
        val previous = cold.previewPrevious(updated, base).use { cold.install(it) }
        val on = cold.apply(previous, previous.order.place(base, 0))
        assertEquals("茶叶蛋", on.foods.getValue(egg).name)
        assertEquals(dish.name, menu.followPacks(on).dishes.single().name)
        cold.apply(on, on.order.remove(base))
        val restarted = seeded()
        assertTrue(restarted.open().installed.isEmpty())
        assertFalse(restarted.open().defines(egg))
        assertEquals("茶叶蛋", restarted.install(sample()).foods.getValue(egg).name)
    }

    @Test fun aSameIdImportIsNeverSilentlyReplacedAndBrokenSeedsDoNotConsumeFirstRun() {
        assertThrows(PackError::class.java) { seeded(byteArrayOf(1, 2)).open() }
        assertTrue(folder.listFiles()!!.isEmpty())
        val before = PackStore(folder).install(sample(name = "旧版原味"))
        val after = seeded().open()
        assertEquals(before.packs, after.packs)
        assertTrue(after.previous.isEmpty())
        assertEquals(after.order, seeded(byteArrayOf()).open().order)
    }

    @Test fun legacySeatsKeepTheirNameAndReferenceWhenTheirModelHasNoProvider() {
        val dish = MenuDish("old", "我家的蛋", "tea_egg")
        val menu = FamilyLobby().begin().menu.copy(dishes = listOf(dish))
        val ledger = MealLedger(temp.newFile().also { it.delete() })
        val table = DiningTable.serve(ledger, menu, Combination(), TableRules(), Quality.AUTO, library = PackLibrary())!!
        val key = table.state.wall.single()
        assertEquals(DishCard.Face("我家的蛋", "old", foodId = egg), DishCard.face(key))
        assertEquals("tea_egg", ledger.order(menu.id)!!.seats.single().model)
        assertEquals(key, DiningTable.resume(ledger, menu, TableRules(), Quality.AUTO, seeded().open())!!.state.wall.single())
    }

    @Test fun missingSceneStillCarriesTheSameDishFromRevealToRestButDoesNotMaskCorruptData() {
        for (meal in Meal.entries) {
            val scene = familyScene(true, meal, true)!!
            var released = false
            val missing = scene.prepareOrSimple({ released = true }) { throw FileNotFoundException(it.folder) }
            assertTrue(released)
            val show = DeskShow(false, null, missing)
            assertFalse(show.playTrack)
            val wall = listOf("one")
            fun frame(ms: Float?) = Serving(null, wall, 720f, ms, 0f).items.single()
            val moving = frame(show.elapsed(680))
            assertEquals("one", moving.key)
            assertNotEquals(frame(null).pose, moving.pose)
            assertEquals(frame(null), frame(show.elapsed(TableService.span(1).toLong())))
            assertThrows(IllegalStateException::class.java) {
                scene.prepareOrSimple({ fail() }) { error("坏摄影表") }
            }
        }
    }

    @Test fun threePackPreviewsSkipFacetsAndRepeatedFilesOfOneDish() {
        val folders = listOf("burger", "french_fries", "ramen", "fried_chicken").map { "assets/shiyun/food/$it/" }
        val facets = listOf("flavor", "method", "ingredient").map { "assets/shiyun/facet/$it.json" }
        val rows = facets + folders.flatMap { listOf(it + "food.json", it + "model.tray", it + "preview.webp") }
        assertEquals(folders.take(3).map { it + "food.json" }.toSet(), packPreviewPaths(rows))
        val overlay = folders.first() + "textures/plate.png"
        assertEquals(setOf(overlay), packPreviewPaths(facets + overlay))
    }

    private fun officialFiles(): Map<String, File> {
        val path = System.getenv("SHIYUN_BASE_PACK")
        assumeNotNull(path)
        val baseFile = File(path!!)
        fun sibling(env: String, name: String) =
            System.getenv(env)?.let { File(it) } ?: File(baseFile.parentFile, name)
        return linkedMapOf(
            "packs/base.sypack" to baseFile,
            "packs/drinks-soups.sypack" to sibling("SHIYUN_DRINKS_SOUPS_PACK", "drinks-soups.sypack"),
            "packs/western.sypack" to sibling("SHIYUN_WESTERN_PACK", "western.sypack"),
        )
    }

    private fun officialStore(files: Map<String, File> = officialFiles()) =
        PackStore.family(folder, openAsset = { path -> files.getValue(path).inputStream() }) { _, _ -> }

    @Category(BakedAssets::class)
    @Test fun newFoodsAreSearchableAndDrawnFromTheSavedMenuWithoutTheSourcePack() {
        val library = officialStore().open()
        val home = FamilyLobby(meal = Meal.BREAKFAST)
        val menu = home.begin().menu
        val picker = PickerColumns(menu.stock(library = library), menu.categories, library.labels, foods = library.foods)
        val queries = mapOf("拿铁 饮品 冲调" to "coffee", "炸肉馅饼 油炸 肉类" to "fried_meat_pie",
            "东北烤冷面 煎烙" to "kao_leng_mian", "鲜虾肠粉 蒸制 水产" to "cheung_fun")
        val dishes = queries.map { (text, key) ->
            val dish = picker.shelf(PickerAxis.GROUP.id, emptyMap(), text).shown.single()
            assertEquals("shiyun:food/$key", dish.foodId)
            if (key == "coffee") assertEquals(setOf("冲调"), dish.methods)
            assertNull(LegacyFoods.foodId(key))
            dish
        }
        val saved = MenuCodec.encode(home.save(menu.copy(dishes = dishes)))
        val offline = PackStore(folder) { _, _ -> }.open()
        val reopened = MenuCodec.decode(saved).active!!
        val plan = Combination(counts = mapOf("主食" to 2, "点心" to 1, "饮品" to 1))
        val table = Recipe(reopened, plan, TableRules(repeat = RepeatRule.NEVER)).draw()!!
        assertEquals(dishes.map { it.foodId }.toSet(), table.seats.map { it.foodId }.toSet())
        for (seat in table.seats) assertNotNull(offline.tray(seat.foodId!!))
    }

    @Category(BakedAssets::class)
    @Test fun lunchCanBeAHomeMealOrJustOneWokFriedStapleAfterReopening() {
        val library = officialStore().open()
        val home = FamilyLobby(meal = Meal.LUNCH)
        val menu = home.begin().menu
        val columns = PickerColumns(menu.stock(library = library), menu.categories, library.labels, foods = library.foods)
        fun find(text: String) = columns.shelf(PickerAxis.GROUP.id, emptyMap(), text).shown
        assertEquals(setOf("土豆炖牛腩", "萝卜牛肉汤"), find("牛腩 炖煮").map { it.name }.toSet())
        assertEquals(setOf("紫菜蛋花汤", "番茄蛋汤"), find("蛋花汤 汤羹").map { it.name }.toSet())
        assertEquals("牛肉锅贴", find("南京锅贴 煎烙").single().name)
        assertEquals("饭团", find("海苔饭团 水产").single().name)
        assertEquals("燕麦碗", find("热燕麦粥 主食").single().name)
        assertEquals("牛角包", find("可颂 烘烤").single().name)
        assertEquals("拍黄瓜", find("蒜泥拍黄瓜 配菜").single().name)
        assertEquals("九宫格火锅", find("重庆火锅 辛辣").single().name)
        assertEquals("烤生蚝", find("蒜蓉生蚝 水产").single().name)
        assertEquals("意大利面", find("肉酱意面 主食").single().name)
        val chosen = listOf("白米饭", "土豆炖牛腩 炖煮", "土豆丝 酸辣", "紫菜蛋花汤 汤羹").map { find(it).single() }
        val saved = MenuCodec.encode(home.save(menu.copy(dishes = chosen)))
        val reopened = MenuCodec.decode(saved).active!!
        val portions = listOf("主食", "主菜", "配菜", "汤羹").associateWith { 1 }
        val order = Recipe(reopened, Combination(counts = portions), TableRules()).draw()!!
        assertEquals(chosen.map { it.foodId }, order.seats.map { it.foodId })
        val offline = PackStore(folder) { _, _ -> }.open()
        for (seat in order.seats) assertNotNull(offline.tray(seat.foodId!!))
        val quick = find("主食 炒制")
        val names = setOf("蛋炒饭", "扬州炒饭", "腊肠炒饭", "干炒牛河", "肉丝炒米粉", "鸡蛋炒面", "肉丝炒面")
        assertTrue(quick.map { it.name }.containsAll(names))
        assertEquals(setOf("干炒牛河", "肉丝炒米粉"), find("炒粉 主食").map { it.name }.toSet())
        assertEquals("干炒牛河", find("牛肉炒河粉").single().name)
        assertEquals("番茄炒蛋", find("西红柿炒鸡蛋").single().name)
        assertEquals("白切鸡", find("白斩鸡 肉类").single().name)
        assertEquals("清蒸鲈鱼", find("鲈鱼 蒸制 水产").single().name)
        assertEquals("红烧鱼", find("红烧鱼 主菜 烧制").single().name)
        assertEquals("虾仁滑蛋", find("滑蛋虾仁 蛋品 水产").single().name)
        assertEquals("手撕包菜", find("手撕卷心菜 配菜").single().name)
        assertEquals("香菇油菜", find("香菇青菜 蔬果").single().name)
        val single = Recipe(menu.copy(dishes = quick), Combination(), TableRules()).draw()!!
        assertTrue(quick.any { it.foodId == single.seats.single().foodId })
    }

    @Category(BakedAssets::class)
    @Test fun officialThemesCanBeDisabledAndRestoredIndependently() {
        val store = officialStore()
        val full = store.open()
        val western = "@shiyun/western"
        val drinks = "@shiyun/drinks-soups"
        assertEquals(listOf(base, drinks, western), full.order.enabled)
        fun ids(pack: String) = full.installed.getValue(pack).foods.keys
        assertEquals(setOf("burger", "french_fries", "ramen", "fried_chicken",
            "steak", "spaghetti", "pizza", "baked_rice", "sushi", "onigiri", "tonkatsu", "bibimbap",
            "tteokbokki", "croissant", "toast", "egg_tart", "pineapple_bun", "bagel", "doughnut",
            "chicken_salad", "avocado_salad"),
            ids(western).map { it.substringAfter('/') }.toSet())
        assertEquals(setOf(
            "soy_milk", "coffee", "yogurt", "hulatang", "seaweed_egg_soup", "cola", "ice_cream",
            "tomato_egg_soup", "hot_sour_soup", "mushroom_tofu_soup", "melon_rib_soup",
            "corn_chicken_soup", "radish_beef_soup", "pearl_milk_tea", "lemon_tea", "milk",
            "orange_juice", "mango_pomelo", "mushroom_soup", "fruit_platter", "oatmeal",
        ), ids(drinks).map { it.substringAfter('/') }.toSet())
        val menu = FamilyLobby(meal = Meal.LUNCH).begin().menu
        val stock = menu.stock(library = full)
        val moved = menu.copy(dishes = stock.filter { it.foodId in ids(drinks) })
        val picker = PickerColumns(stock, menu.categories, full.labels, foods = full.foods)
        val lunch = listOf("芝士汉堡", "炸薯条", "冰可乐").map {
            picker.shelf(PickerAxis.GROUP.id, emptyMap(), it).shown.single()
        }
        val saved = MenuCodec.encode(FamilyLobby(meal = Meal.LUNCH).save(menu.copy(dishes = lunch)))
        val plan = Combination(counts = mapOf("主食" to 1, "配菜" to 1, "饮品" to 1))
        val seats = Recipe(MenuCodec.decode(saved).active!!, plan, TableRules()).draw()!!.seats
        assertEquals(lunch.map { it.foodId }, seats.map { it.foodId })
        val off = store.apply(full, full.order.place(drinks, null))
        assertEquals(moved.dishes.size, moved.availability(off).missingCount)
        assertTrue(off.defines("shiyun:food/soy_cruller"))
        assertTrue(off.defines("shiyun:food/wontons"))
        assertNotNull(off.tray("shiyun:food/ramen"))
        val cold = PackStore(folder) { _, _ -> }
        val reopened = cold.open()
        assertEquals(off.order, reopened.order)
        val back = cold.apply(reopened, reopened.order.place(drinks, 1))
        assertEquals(0, moved.availability(back).missingCount)
        for (seat in seats) assertNotNull(back.tray(seat.foodId!!))
        val onlyDrinks = cold.apply(back, back.order.place(base, null).place(western, null))
        assertEquals(ids(drinks), onlyDrinks.foods.keys)
        assertNotNull(onlyDrinks.tray("shiyun:food/soy_milk"))
        val shelf = PickerColumns(menu.stock(library = onlyDrinks), menu.categories, onlyDrinks.labels,
            foods = onlyDrinks.foods)
        assertEquals(setOf("可乐", "冰淇淋", "柠檬茶", "牛奶", "鲜榨橙汁", "杨枝甘露"),
            shelf.shelf(PickerAxis.GROUP.id, emptyMap(), "饮品 冷制").shown.map { it.name }.toSet())
    }

    // 显式提供 Gradle/CLI 产物时做生产读包与逐盘拍摄，不把烘焙挂到常规单测。
    @Category(BakedAssets::class)
    @Test fun catalogAndRedGlazeFromTheAuthorCli() {
        val files = officialFiles()
        val red = System.getenv("SHIYUN_EGG_PATTERN")
        assumeNotNull(red)
        val store = officialStore(files)
        val original = store.open()
        assertEquals(base, original.packs.first().manifest.id)
        // 旧引用只负责兼容，不是货架上限。按实际打包顺序独立列举本次所有定义。
        val legacy = LegacyFoods.menuZipV1.associate { LegacyFoods.foodId(it.key)!! to it.title }
        assertEquals(legacy, original.foods.filterKeys { it in legacy }.mapValues { it.value.name })
        val definition = Regex("assets/shiyun/food/([^/]+)/food[.]json")
        val expected = files.values.flatMap { file ->
            ZipFile(file).use { zip ->
                zip.entries().asSequence().mapNotNull { entry ->
                    definition.matchEntire(entry.name)?.let { "shiyun:food/" + it.groupValues[1] }
                }.toList()
            }
        }
        assertEquals(expected.size, expected.toSet().size)
        assertEquals(expected, original.foods.keys.toList())
        fun decode(bytes: ByteArray): TrayPixels {
            // Android 只编译 SDK 类；运行这项离线实包测试的桌面 JDK 才提供 PNG 解码器。
            val read = Class.forName("javax.imageio.ImageIO").getMethod("read", java.io.InputStream::class.java)
            val image = read.invoke(null, bytes.inputStream())!!
            val type = image.javaClass
            val width = type.getMethod("getWidth").invoke(image) as Int
            val height = type.getMethod("getHeight").invoke(image) as Int
            val int = Int::class.java
            val rgb = type.getMethod("getRGB", int, int, int, int, IntArray::class.java, int, int)
            return TrayPixels(width, height, rgb.invoke(image, 0, 0, width, height, null, 0, width) as IntArray)
        }
        for (id in expected) {
            val food = original.foods.getValue(id)
            assertTrue(food.categories.isNotEmpty())
            assertEquals(food.tags.toSet(), original.labels.tagsFor(id).map { it.id }.toSet())
            assertNotNull(original.tray(id))
            assertNotNull(original.lettering(id))
            assertNotNull(original.preview(id))
            assertTrue(original.modelPreview(id, ::decode)!!.argb.any { it != 0 })
        }
        for (meal in Meal.entries) {
            val menu = FamilyLobby(meal = meal).begin().menu
            val rows = menu.stock(emptyList(), library = original)
            assertTrue(menu.dishes.isEmpty())
            assertEquals(expected, rows.map { it.foodId })
            assertTrue(rows.all { it.flavors.isNotEmpty() && it.methods.isNotEmpty() && it.ingredients.isNotEmpty() })
        }
        val tray = original.tray(egg)!!
        val slots = tray.mesh.slots.associateBy { it.name }
        assertEquals(mapOf("egg" to "egg-v1", "plate" to "plate-v1"), slots.mapValues { it.value.layout })
        val before = original.modelPreview(egg, ::decode)!!.argb
        val changed = store.install(File(red!!).readBytes())
        val next = changed.tray(egg)!!
        assertArrayEquals(tray.bytes, next.bytes)
        fun layer(key: String) = slots.getValue(key)
        assertArrayEquals(tray.texture(layer("plate")), next.texture(layer("plate")))
        assertFalse(tray.texture(layer("egg"))!!.contentEquals(next.texture(layer("egg"))))
        assertFalse(before.contentEquals(changed.modelPreview(egg, ::decode)!!.argb))
        val restored = store.apply(changed, changed.order.place(changed.order.enabled.first(), null))
        assertArrayEquals(before, restored.modelPreview(egg, ::decode)!!.argb)
    }
}
