package com.suian.shiyungacha

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayInputStream
import java.io.File
import java.io.InputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class MarketSessionTest {
    @get:Rule val temp = TemporaryFolder()
    private val store by lazy { PackStore(File(temp.root, "packs")) }
    private val published = mutableListOf<PackLibrary>()
    private var closes = 0

    private val address = "https://example.org/shiyun-index.json"
    private val campus = MarketSource("campus", "食堂", "师傅", "CC0", "", "", 1, address,
        emptyList(), address)
    private val originals = mutableMapOf<String, File>()
    private val downloads = mutableListOf<MarketFile>()
    private fun dish(slug: String, name: String, version: String = "1.0.0", namespace: String = "campus"): MarketItem {
        val file = temp.newFile()
        val id = "$namespace:food/$slug"
        val pack = "@$namespace/food-$slug"
        ZipOutputStream(file.outputStream()).use { out ->
            out.putNextEntry(ZipEntry("manifest.json"))
            out.write("""{"format":1,"id":"$pack","name":"$name","version":"$version","authors":["师傅"]}""".encodeToByteArray())
            out.putNextEntry(ZipEntry("assets/$namespace/food/$slug/food.json"))
            out.write("""{"name":"$name"}""".encodeToByteArray())
        }
        originals[id] = file
        return MarketItem(id, pack, version, name, "", "家常", emptyList(), emptyList(), emptyList(), false,
            file.length(), file.marketDigest(), "dish-$slug-$version.sypack", "thumb-$slug.webp", "b".repeat(64), 1)
    }
    private val feed = object : MarketFeed {
        val calls = mutableListOf<String>()
        var saved = emptyList<MarketSource>()

        override fun sources() = saved.also { calls += "本地" }
        override fun previous(candidate: MarketSource) = saved.firstOrNull { it.namespace == candidate.namespace }
        override fun inspect(address: String) = campus.also { calls += address }
        override fun inspectZip(input: InputStream): MarketSource {
            calls += "读取ZIP"
            input.read()
            return campus.copy(offline = true, foods = listOf(dish("rice", "米饭")))
        }
        var reject = false
        override fun subscribe(candidate: MarketSource): List<MarketSource> {
            calls += "订阅"
            if (reject) throw PackError("无法保存来源")
            saved = listOf(candidate)
            return saved
        }
        override fun unsubscribe(source: MarketSource): List<MarketSource> {
            calls += "退订"
            saved = saved - source
            return saved
        }
        override fun refresh(source: MarketSource) = saved.also { calls += "刷新" }
        override fun discardCandidate() { calls += "丢弃" }
        var beforePreview: () -> Unit = {}
        override fun preview(source: MarketSource, item: MarketItem): ByteArray {
            beforePreview()
            return byteArrayOf(7)
        }
        var beforeDownload: (MarketItem) -> Unit = {}
        override fun download(source: MarketSource, item: MarketItem): MarketFile {
            calls += item.id
            beforeDownload(item)
            val copy = originals.getValue(item.id).copyTo(temp.newFile(), overwrite = true)
            return MarketFile(source, item, copy).also { downloads += it }
        }
    }

    private fun host(): MarketHost {
        val caller = Thread.currentThread()
        return object : MarketHost {
            override val packs = store
            override val marketFeed: MarketFeed get() {
                assertNotSame("来源目录不可在点击线程读取", caller, Thread.currentThread())
                return feed
            }
        }
    }

    private fun CoroutineScope.open(requested: Set<String>? = null): MarketSession {
        return MarketSession(this, host(), store.open(), requested, { published += it }, { closes++ })
            .also { it.load() }
    }

    private suspend fun CoroutineScope.idle() {
        val tasks = coroutineContext.job.children.toList()
        withTimeout(5_000) { tasks.joinAll() }
    }

    @Test fun offscreenPreviewsAreCancellableAndCannotFloodTheWorkerPool() = runBlocking {
        val items = List(4) { dish("tea$it", "茶$it") }
        val source = campus.copy(foods = items)
        feed.saved = listOf(source)
        val market = open()
        idle()
        val entered = AtomicInteger()
        val ready = CountDownLatch(3)
        val release = CountDownLatch(1)
        feed.beforePreview = {
            entered.incrementAndGet()
            ready.countDown()
            assertTrue(release.await(4, TimeUnit.SECONDS))
        }
        val jobs = items.map { async(start = CoroutineStart.UNDISPATCHED) { market.preview(source, it) } }
        try {
            withContext(Dispatchers.IO) { assertTrue(ready.await(3, TimeUnit.SECONDS)) }
            jobs.last().cancel()
            market.close()
        } finally {
            release.countDown()
        }
        jobs.dropLast(1).forEach { assertNull(it.await()) }
        jobs.last().join()
        assertEquals(3, entered.get())
    }

    @Test fun leavingTheRowInterruptsTheActualPreviewRead() = runBlocking {
        val item = dish("tea", "茶")
        val source = campus.copy(foods = listOf(item))
        feed.saved = listOf(source)
        val market = open()
        idle()
        val started = CountDownLatch(1)
        val stopped = CountDownLatch(1)
        feed.beforePreview = {
            started.countDown()
            try { Thread.sleep(2500) } catch (e: InterruptedException) {
                stopped.countDown()
                throw e
            }
        }
        val task = launch(start = CoroutineStart.UNDISPATCHED) { market.preview(source, item) }
        assertTrue(started.await(2, TimeUnit.SECONDS))
        task.cancel()
        assertTrue(stopped.await(1, TimeUnit.SECONDS))
        task.join()
        assertNull(market.view.error)
    }

    @Test fun offlineReplacementShowsTheActiveAddressAndRequiresConfirmationBeforeSwitching() = runBlocking {
        feed.saved = listOf(campus)
        val market = open()
        idle()
        fun inspect() {
            market.pickZip()
            market.launchPicker { }
            market.pickedZip { ByteArrayInputStream(byteArrayOf(1)) }
        }
        inspect()
        idle()
        assertEquals(address, market.view.replacing!!.endpoint)
        assertTrue(market.view.candidate!!.offline)
        assertEquals(listOf(campus), feed.saved)
        market.discardCandidate()
        idle()
        assertNull(market.view.replacing)
        assertEquals(listOf(campus), feed.saved)
        inspect()
        idle()
        market.subscribe()
        idle()
        assertTrue(feed.saved.single().offline)
        assertNull(market.view.replacing)
        assertTrue(published.isEmpty())
    }

    @Test fun localOpenInspectionAndExplicitConsentAreSeparateAndClosedCallbacksAreIgnored() = runBlocking {
        val market = open()
        idle()
        assertEquals(listOf("本地"), feed.calls)
        market.inspect(address)
        idle()
        assertEquals(campus, market.view.candidate)
        assertTrue(market.view.sources.isEmpty())
        market.discardCandidate()
        idle()
        market.subscribe()
        assertTrue(feed.saved.isEmpty())
        market.inspect(address)
        idle()
        market.subscribe()
        idle()
        assertNull(market.view.candidate)
        assertEquals(listOf(campus), market.view.sources)
        market.refresh(campus)
        idle()
        market.unsubscribe(campus)
        idle()
        market.close()
        market.inspect(address)
        market.close()
        idle()
        assertEquals(1, closes)
        assertEquals(listOf("本地", address, "丢弃", address, "订阅", "刷新", "退订"), feed.calls)
        assertTrue(market.view.sources.isEmpty())
        assertTrue(published.isEmpty())
    }

    @Test fun repairAcceptsOnlyMissingItemsAndAnInterruptedBatchPublishesNothingBeforeRetry() = runBlocking {
        val rice = dish("rice", "炒饭")
        val tea = dish("tea", "奶茶")
        val extra = dish("buns", "包子")
        feed.saved = listOf(campus.copy(foods = listOf(rice, tea, extra)))
        val market = open(setOf(rice.id, tea.id))
        val initial = store.published!!
        assertEquals(setOf(rice.id, tea.id), market.view.missing)
        idle()
        market.install(listOf(rice, extra))
        idle()
        assertNotNull(market.view.error)
        assertEquals(listOf("本地"), feed.calls)
        market.install(listOf(rice, tea.copy(version = "2.0.0")))
        idle()
        assertEquals(listOf("本地"), feed.calls)

        // 明确把第二次点击放在首批仍在读取时，而不是赌工作线程还没返回。
        val secondStarted = CompletableDeferred<Unit>()
        val interrupt = CountDownLatch(1)
        feed.beforeDownload = {
            if (it == tea) {
                secondStarted.complete(Unit)
                assertTrue(interrupt.await(5, TimeUnit.SECONDS))
                throw PackError("奶茶下载中断")
            }
        }
        market.install(listOf(rice, rice, tea))
        try {
            withTimeout(3_000) { secondStarted.await() }
            market.install(listOf(tea))
        } finally {
            interrupt.countDown()
        }
        idle()
        assertEquals(listOf("本地", rice.id, tea.id), feed.calls)
        assertTrue(market.view.error.orEmpty().contains("奶茶下载中断"))
        assertFalse(downloads.single().file.exists())
        assertSame(initial, store.published)
        assertTrue(published.isEmpty())
        assertEquals(setOf(rice.id, tea.id), market.view.missing)

        feed.beforeDownload = {}
        market.install(listOf(rice, rice, tea))
        idle()
        assertNull(market.view.error, market.view.error)
        assertSame(store.published, published.single())
        assertTrue(downloads.none { it.file.exists() })
        assertTrue(market.view.missing.isEmpty())
        assertEquals(setOf(rice.id, tea.id), market.view.installed.keys)
        assertEquals(listOf("本地", rice.id, tea.id, rice.id, tea.id), feed.calls)
        market.install(listOf(extra))
        idle()
        assertEquals(3, downloads.size)
        assertEquals(setOf(rice.id, tea.id), PackStore(File(temp.root, "packs")).open().foods.keys)
    }

    @Test fun repairProgressUsesTheLocalCopyRatherThanTheLatestFeaturedList() = runBlocking {
        val egg = dish("egg", "茶叶蛋", namespace = "shiyun").copy(bundled = true)
        val coffee = dish("coffee", "咖啡", namespace = "shiyun").copy(featured = true)
        feed.saved = listOf(campus.copy(namespace = "shiyun", foods = listOf(egg, coffee)))
        val market = open(setOf(egg.id, coffee.id))
        idle()
        val progress = mutableListOf<String>()
        feed.beforeDownload = {
            progress += requireNotNull(market.view.busy)
            if (it == coffee) throw PackError("没有网络")
        }
        market.install(listOf(egg, coffee))
        idle()
        assertEquals(listOf("读取 1/2 · 茶叶蛋", "下载 2/2 · 咖啡"), progress)
        assertEquals("没有网络", market.view.error)
        assertTrue(published.isEmpty())
    }

    @Test fun zipPickerIsSingleUseAndKeepsItsPreviewOnARejectedSubscription() = runBlocking {
        val market = open()
        idle()
        market.pickZip()
        market.launchPicker { throw IllegalStateException("没有文件管理器") }
        assertNotNull(market.view.error)
        assertNull(market.view.busy)
        market.pickZip()
        market.launchPicker {}
        market.pickedZip(null)
        market.pickedZip { error("已取消") }
        assertNull(market.view.error)
        assertEquals(listOf("本地"), feed.calls)

        market.pickZip()
        assertTrue(market.needsPicker)
        market.launchPicker {}
        assertFalse(market.needsPicker)
        market.launchPicker { fail("重组或转屏不能再次弹出选择器") }
        val input = object : ByteArrayInputStream(byteArrayOf(1)) {
            var closed = false
            override fun close() { closed = true }
        }
        market.pickedZip { input }
        market.pickedZip { error("第二次回调不应打开流") }
        idle()
        assertTrue(input.closed)
        val candidate = market.view.candidate!!
        assertTrue(candidate.offline)
        assertArrayEquals(byteArrayOf(7), market.preview(candidate, candidate.foods.single()))
        assertTrue(feed.saved.isEmpty())
        feed.reject = true
        market.subscribe()
        idle()
        assertEquals("无法保存来源", market.view.error)
        assertSame(candidate, market.view.candidate)
        assertTrue(market.view.sources.isEmpty())
        feed.reject = false
        market.subscribe()
        idle()
        assertEquals(listOf(candidate), market.view.sources)
        assertNull(market.view.candidate)
        assertTrue(downloads.isEmpty())
    }

    @Test fun closeDuringABlockedReadClosesTheProviderAndDiscardsLateBytes() = runBlocking {
        val market = open()
        idle()
        val started = CompletableDeferred<Unit>()
        val released = CountDownLatch(1)
        val input = object : InputStream() {
            override fun read(): Int {
                started.complete(Unit)
                assertTrue(released.await(3, TimeUnit.SECONDS))
                return 42
            }
            override fun close() { released.countDown() }
        }
        market.pickZip()
        market.launchPicker {}
        market.pickedZip { input }
        withTimeout(5_000) { started.await() }
        assertTrue(market.view.cancellable)
        market.close()
        idle()
        assertEquals(0L, released.count)
        assertNull(market.view.candidate)
        assertEquals(listOf("本地", "读取ZIP", "丢弃"), feed.calls)
        assertTrue(feed.saved.isEmpty())
        assertEquals(1, closes)
    }

    @Test fun lateDownloadCannotCommitAndAnExplicitReentryCanRetry() = runBlocking {
        val tea = dish("tea", "奶茶")
        feed.saved = listOf(campus.copy(foods = listOf(tea)))
        val started = CompletableDeferred<Unit>()
        val release = CountDownLatch(1)
        feed.beforeDownload = {
            started.complete(Unit)
            // 文件提供方可能忽略线程中断，把已在途的文件交还给应用。
            try { assertTrue(release.await(3, TimeUnit.SECONDS)) }
            catch (_: InterruptedException) { assertTrue(release.await(3, TimeUnit.SECONDS)) }
        }
        val first = open()
        idle()
        first.install(listOf(tea))
        withTimeout(5_000) { started.await() }
        try {
            assertTrue(first.view.busy.orEmpty().contains("1/1"))
            assertTrue(first.view.cancellable)
            first.close()
        } finally {
            release.countDown()
        }
        idle()
        assertEquals(1, closes)
        assertTrue(published.isEmpty())
        assertFalse(downloads.single().file.exists())
        assertTrue(store.published!!.foods.isEmpty())
        val again = open()
        idle()
        first.install(listOf(tea))
        again.install(listOf(tea))
        idle()
        assertEquals(setOf(tea.id), published.single().foods.keys)
        assertEquals(2, downloads.size)
    }

    @Test fun cancellingAnInterruptibleTransferStopsTheWorkerBeforeItsTimeout() = runBlocking {
        val rice = dish("rice", "米饭")
        feed.saved = listOf(campus.copy(foods = listOf(rice)))
        val started = CompletableDeferred<Unit>()
        var interrupted = false
        feed.beforeDownload = {
            started.complete(Unit)
            try { CountDownLatch(1).await(2, TimeUnit.SECONDS) }
            catch (e: InterruptedException) { interrupted = true; throw e }
        }
        val market = open()
        idle()
        market.install(listOf(rice))
        withTimeout(5_000) { started.await() }
        market.close()
        idle()
        assertTrue("取消应打断来源层的阻塞下载", interrupted)
        assertTrue(downloads.isEmpty())
        assertTrue(published.isEmpty())
        assertEquals(1, closes)
    }

    @Test fun failedSwitchKeepsTheOriginalAndUpdatingOneDishLeavesTheOtherOneAlone() = runBlocking {
        val tea = dish("tea", "奶茶")
        val rice = dish("rice", "米饭")
        val source = campus.copy(foods = listOf(tea, rice))
        feed.saved = listOf(source)
        val market = open()
        idle()
        market.install(listOf(tea, rice))
        idle()
        val before = published.single()
        val next = dish("tea", "现泡奶茶", version = "1.0.1")
        feed.saved = listOf(source.copy(revision = 2, foods = listOf(next, rice)))
        market.refresh(source)
        idle()
        val file = originals.getValue(tea.id)
        val valid = file.readBytes()
        file.writeText("损坏的单菜包")
        market.install(listOf(next))
        idle()
        assertSame(before, store.published)
        assertSame(before, published.single())
        assertNotNull(market.view.error)
        assertTrue(downloads.none { it.file.exists() })
        file.writeBytes(valid)
        market.install(listOf(next))
        idle()
        assertEquals("1.0.1", market.view.installed.getValue(tea.id).version)
        assertSame(before.source(rice.id), store.published!!.source(rice.id))
        assertEquals(1, downloads.count { it.item.id == rice.id })
        assertTrue(market.view.message.orEmpty().contains("已更新"))
        market.edit(tea.id, MarketEdit.ROLLBACK)
        idle()
        assertEquals("1.0.0", market.view.installed.getValue(tea.id).version)
        assertEquals("奶茶", store.published!!.foods.getValue(tea.id).name)
    }

    @Test fun repairCanOnlyEnableItsOwnDisabledItemAndUnsubscribingNeverRemovesTheLocalCopy() = runBlocking {
        val tea = dish("tea", "奶茶")
        val rice = dish("rice", "米饭")
        val source = campus.copy(foods = listOf(tea, rice))
        feed.saved = listOf(source)
        val market = open()
        idle()
        market.install(listOf(tea, rice))
        idle()
        market.edit(tea.id, MarketEdit.DISABLE)
        idle()
        assertFalse(market.view.installed.getValue(tea.id).enabled)
        market.unsubscribe(source)
        idle()
        assertTrue(market.view.sources.isEmpty())
        assertEquals(setOf(tea.id, rice.id), market.view.installed.keys)
        market.close()
        val repair = open(setOf(tea.id))
        idle()
        repair.edit(rice.id, MarketEdit.REMOVE)
        idle()
        repair.edit(tea.id, MarketEdit.REMOVE)
        idle()
        assertEquals(2, published.size)
        repair.edit(tea.id, MarketEdit.ENABLE)
        idle()
        assertEquals(3, published.size)
        assertTrue(repair.view.missing.isEmpty())
        assertTrue(repair.view.installed.getValue(tea.id).enabled)
        assertEquals(setOf(tea.id, rice.id), store.published!!.foods.keys)
        assertEquals(2, downloads.size)
    }

    @Test fun installingDuringSupplyRefreshesTheDraftButKeepsTheMealsTemporaryCountsAndBudget() = runBlocking {
        val coffee = dish("coffee", "咖啡")
        feed.saved = listOf(campus.copy(foods = listOf(coffee)))
        val market = open()
        idle()
        val menu = MealMenu("home", Meal.BREAKFAST, "早饭", categoriesFor(Meal.BREAKFAST), listOf(
            MenuDish("a", "楼下拿铁", foodId = coffee.id, groups = setOf("主食"), adoption = DishAdoption()),
        ))
        val draft = EditBasket(menu, Combination(), allowRepeat = true, writing = "草稿")
        val amount = PortionEdit(false, mapOf("主食" to 2), name = "工作餐", budgetFen = 1200L)
        val adding = MealPath(FamilyLobby().save(menu).edit(draft)).measure().tune(amount).supply()
        market.install(listOf(coffee))
        idle()
        val library = published.single()
        val next = adding.withBook(adding.lobby.registerDefinitions(library).followPacks(library))
        val basket = next.basket!!
        assertEquals(amount.combination, basket.plan)
        assertFalse(basket.allowRepeat)
        assertEquals("草稿", basket.writing)
        assertEquals(coffee.packId, basket.menu.dishes.single().reference!!.source!!.id)
        val previous = next.back().edit().basket!!
        assertEquals(draft.plan, previous.plan)
        assertTrue(previous.allowRepeat)
        assertEquals(amount, next.back().panel!!.amount)
        assertEquals(amount, next.save().panel!!.amount)
    }

    @Test fun packOrderBlocksConcurrentMarketChangesAndClosingRestoresTheExactImportPreview() = runBlocking {
        val rice = dish("rice", "米饭")
        val tea = dish("tea", "奶茶")
        feed.saved = listOf(campus.copy(foods = listOf(tea)))
        originals.getValue(rice.id).inputStream().use { input ->
            store.preview(input).use { store.install(it) }
        }
        val state = PackTransferState(host())
        state.load(store)
        state.show()
        state.arrange(state.order!!.place(rice.packId, null))
        state.showMarket(scope = this)
        assertSame(PackPage.ListPacks, state.page)
        assertTrue(feed.calls.isEmpty())
        assertTrue(state.dirty)
        state.arrange(state.library!!.order)
        state.showMarket(scope = this)
        idle()
        state.dismiss(state.page as PackPage.Market)
        assertSame(PackPage.ListPacks, state.page)
        state.dismiss(PackPage.ListPacks)

        val meal = MealMenu("mine", Meal.LUNCH, "午休", emptyList(), listOf(
            MenuDish("a", "楼下的拿铁", foodId = tea.id, adoption = DishAdoption(), priceFen = 850),
        ))
        val menu = MenuTransferState()
        menu.pick(null) {}
        menu.preview({ it }) { MenuParcel(meal, emptyMap()) }
        val preview = menu.page as TransferPage.Preview
        state.showMarket(preview.parcel.menu.availability(state.library!!).missingIds, this)
        idle()
        val market = (state.page as PackPage.Market).session
        market.install(listOf(tea))
        idle()
        assertSame(store.published, state.library)
        market.close()
        assertNull(state.page)
        assertSame(preview, menu.page)
        assertEquals(meal, preview.parcel.menu)
        assertTrue(meal.availability(state.library!!).ready)
        val after = meal.followPacks(state.library!!).dishes.single()
        assertEquals("楼下的拿铁", after.name)
        assertEquals(850L, after.priceFen)
        assertNull(after.adoption!!.source)
        assertEquals(listOf(rice.packId), state.order!!.enabled)
    }
}
