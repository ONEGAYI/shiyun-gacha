package com.suian.shiyungacha

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class PackLoadingTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")

    private fun sample(images: Boolean = false): ByteArray {
        val data = ByteArrayOutputStream()
        ZipOutputStream(data).use { zip ->
            fun add(path: String, content: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(content.encodeToByteArray())
            }
            add("manifest.json", """{"format":1,"id":"@home/tea","name":"茶摊","version":"1.0.0","authors":["家人"]}""")
            add("assets/home/food/tea/food.json", """{"name":"奶茶"}""")
            if (images) {
                add("icon.png", "图标")
                add("assets/home/food/tea/preview.webp", "签面")
            }
        }
        return data.toByteArray()
    }

    @Test fun firstMealYieldsToTheCallerUntilTheExistingLoadPublishes() = runBlocking {
        val reading = CompletableDeferred<Unit>()
        val release = CountDownLatch(1)
        var opens = 0
        val store = PackStore(folder, bundled = {
            opens++
            reading.complete(Unit)
            release.await(3, TimeUnit.SECONDS)
            sample().inputStream()
        })
        val state = PackTransferState()
        val preload = launch { state.load(store) }
        withTimeout(5000) { reading.await() }
        val entrance = MealEntrance(store)
        val opened = mutableListOf<PackLibrary?>()
        entrance.start { fail("返回后不能开抽") }
        val cancelled = entrance.waiting!!
        val early = launch(start = CoroutineStart.UNDISPATCHED) { entrance.continueWhenReady(cancelled) }
        entrance.cancel(cancelled)
        entrance.start { opened += store.published }
        entrance.start { fail("连点不能抢掉接着选") }
        val resume = entrance.waiting!!
        // 从点击线程直接进入，不把阻塞藏在测试调度器里。
        val meal = launch(start = CoroutineStart.UNDISPATCHED) { entrance.continueWhenReady(resume) }
        try {
            assertFalse("预读未放行时必须先交还点击线程，不能抢锁或拿空库开抽", meal.isCompleted)
            assertTrue(opened.isEmpty())
        } finally {
            release.countDown()
        }
        joinAll(preload, early, meal)
        entrance.continueWhenReady(resume)
        assertNull(entrance.waiting)
        assertEquals("奶茶", opened.single()!!.foods.getValue("home:food/tea").name)
        assertSame(state.library, opened.single())
        assertSame(state.library, store.snapshot())
        assertEquals(1, opens)
    }

    @Test fun failureDoesNotRescanAtEveryMealAndSettingsCanRetry() = runBlocking {
        var reads = 0
        val caller = Thread.currentThread()
        val store = PackStore(folder, bundled = {
            assertNotSame(caller, Thread.currentThread())
            if (++reads == 1) throw IOException("空间不足")
            sample().inputStream()
        })
        val state = PackTransferState()
        val entrance = MealEntrance(store)
        var meals = 0
        entrance.start { meals++ }
        entrance.continueWhenReady(entrance.waiting!!)
        state.load(store)
        assertNotNull(state.loadError)
        assertTrue(state.library!!.foods.isEmpty())
        entrance.start { meals++ }
        assertEquals(2, meals)
        assertEquals(1, reads)
        state.load(store)
        assertNull(state.loadError)
        assertEquals(2, reads)
        assertTrue(state.library!!.defines("home:food/tea"))
    }

    @Test fun retryAfterACompletelyUnreadableLibraryWaitsForTheNewResult() = runBlocking {
        folder.writeText("目录暂不可用")
        val reading = CompletableDeferred<Unit>()
        val release = CountDownLatch(1)
        val store = PackStore(folder, bundled = {
            reading.complete(Unit)
            release.await(3, TimeUnit.SECONDS)
            sample().inputStream()
        })
        val state = PackTransferState()
        val entrance = MealEntrance(store)
        val meals = mutableListOf<PackLibrary?>()
        state.load(store)
        assertNotNull(state.loadError)
        assertNull(store.published)
        assertTrue(folder.delete())
        entrance.start { meals += store.published }
        assertNull(meals.single())
        assertFalse(folder.exists())
        val retry = launch { state.load(store) }
        try {
            withTimeout(5000) { reading.await() }
            entrance.start { meals += store.published }
            assertEquals("正在重试时不能直接按缺包开抽", 1, meals.size)
        } finally {
            release.countDown()
        }
        entrance.continueWhenReady(entrance.waiting!!)
        retry.join()
        assertNull(state.loadError)
        assertEquals("奶茶", meals[1]!!.foods.getValue("home:food/tea").name)
    }

    @Test fun cancelClosesTheBlockedProviderAndLateBytesCannotDisplaceANewPick() = runBlocking {
        val reading = CompletableDeferred<Unit>()
        val closed = CountDownLatch(1)
        val slow = object : ByteArrayInputStream(sample(images = true)) {
            var calls = 0
            var closedDuringRead = false
            var closeThread: Thread? = null
            override fun read(data: ByteArray, offset: Int, len: Int): Int {
                if (++calls == 1) {
                    reading.complete(Unit)
                    closedDuringRead = closed.await(3, TimeUnit.SECONDS)
                }
                // 有些提供方关流后仍返回已在途的字节。
                return super.read(data, offset, len)
            }
            override fun close() {
                closeThread = Thread.currentThread()
                closed.countDown()
            }
        }
        val verified = mutableListOf<String>()
        val store = PackStore(folder) { path, _ -> verified += path }
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.pick {}
        val old = launch { state.preview(store) { slow } }
        withTimeout(5000) { reading.await() }
        state.dismiss(state.page as PackPage.Reading)
        assertSame(PackPage.ListPacks, state.page)
        state.pick {}
        state.preview(store) { sample().inputStream() }
        val fresh = state.page as PackPage.Preview
        old.join()
        assertTrue("不能等读到结尾才关闭文件", slow.closedDuringRead)
        assertNotSame(Thread.currentThread(), slow.closeThread)
        assertEquals(1, slow.calls)
        assertTrue(verified.isEmpty())
        assertSame(fresh, state.page)
        assertEquals(listOf(fresh.review.pack.file), folder.listFiles()!!.toList())
        state.dismiss(fresh)
        assertTrue(folder.listFiles()!!.isEmpty())
        assertTrue(store.published!!.installed.isEmpty())
    }

    @Test fun cancellingWhileTheProviderOpensClosesItsLateStreamWithoutReading() = runBlocking {
        val opening = CompletableDeferred<Unit>()
        val release = CountDownLatch(1)
        val bytes = sample()
        val late = object : ByteArrayInputStream(bytes) {
            var closes = 0
            override fun close() { closes++ }
        }
        val store = PackStore(folder)
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.pick {}
        val job = launch {
            state.preview(store) {
                opening.complete(Unit)
                release.await(3, TimeUnit.SECONDS)
                late
            }
        }
        try {
            withTimeout(5000) { opening.await() }
            state.dismiss(state.page as PackPage.Reading)
            state.dismiss(PackPage.ListPacks)
        } finally {
            release.countDown()
        }
        job.join()
        assertNull(state.page)
        assertEquals(1, late.closes)
        assertEquals(bytes.size, late.available())
        assertTrue(folder.listFiles()!!.isEmpty())
    }

    @Test fun cancelDuringAnImageCheckSkipsTheNextEntryAndPreservesRollbackFiles() = runBlocking {
        val initial = PackStore(folder) { _, _ -> }
        initial.preview(sample(images = true).inputStream()).use { initial.install(it) }
        initial.preview(sample().inputStream(), compareUpdates = true).use { initial.install(it) }
        val installed = folder.listFiles()!!.toSet()
        for (previous in listOf(false, true)) {
            val checking = CompletableDeferred<Unit>()
            val release = CountDownLatch(1)
            val verified = mutableListOf<String>()
            val store = PackStore(folder) { path, _ ->
                verified += path
                if (path == "icon.png") {
                    checking.complete(Unit)
                    release.await(3, TimeUnit.SECONDS)
                }
            }
            val state = PackTransferState()
            state.load(store)
            val before = state.library
            state.show()
            val job = launch {
                if (previous) state.previewPrevious(store, "@home/tea")
                else {
                    state.pick {}
                    state.preview(store) { sample(images = true).inputStream() }
                }
            }
            try {
                withTimeout(5000) { checking.await() }
                state.dismiss(state.page as PackPage.Reading)
            } finally {
                release.countDown()
            }
            job.join()
            assertEquals("回退预览=$previous", listOf("icon.png"), verified)
            assertSame(PackPage.ListPacks, state.page)
            assertSame(before, store.published)
            assertEquals(installed, folder.listFiles()!!.toSet())
        }
    }
}
