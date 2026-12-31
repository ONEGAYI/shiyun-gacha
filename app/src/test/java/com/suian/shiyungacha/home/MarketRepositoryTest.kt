package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class MarketRepositoryTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "market")
    private val apk = MarketFixture()
    private val author = MarketFixture()
    private val official = apk.encode(apk.catalog().apply { getJSONArray("foods").getJSONObject(0).put("featured", true) })
    private val assets = mapOf(
        "market/shiyun-index.json" to official, "market/thumb-coffee.webp" to apk.thumb,
        "market/dish-coffee-1.0.0.sypack" to apk.pack,
    )
    private val endpoint = "https://menu.test/campus/shiyun-index.json"
    private val image = "https://menu.test/campus/thumb-coffee.webp"
    private val dish = "https://menu.test/campus/dish-coffee-1.0.0.sypack"
    private val requests = mutableListOf<String>()
    private val server = mutableMapOf(
        endpoint to author.encode(author.catalog("campus")), image to author.thumb, dish to author.pack,
    )

    private fun asset(name: String): InputStream = assets.getValue(name).inputStream()
    private fun open() = MarketRepository(folder, ::asset) { url, _ ->
        requests.add(url)
        server[url]?.inputStream() ?: throw IOException("连接中断")
    }
    private fun local() = MarketRepository(folder, ::asset) { url, _ -> throw AssertionError("禁止联网 $url") }

    private fun zip(entries: Map<String, ByteArray>): ByteArray {
        val bytes = ByteArrayOutputStream()
        ZipOutputStream(bytes).use { stream ->
            for ((name, data) in entries) {
                stream.putNextEntry(ZipEntry(name))
                stream.write(data)
                stream.closeEntry()
            }
        }
        return bytes.toByteArray()
    }

    private val files get() = mapOf(
        "dish-coffee-1.0.0.sypack" to author.pack,
        "thumb-coffee.webp" to author.thumb,
        "shiyun-index.json" to server.getValue(endpoint),
    )

    @Test fun sameCatalogSwitchesFromOnlineToPrivateZipAndBackWithoutAPackageRequest() {
        val feed = open()
        val online = feed.subscribe(feed.inspect(endpoint)).last()
        val closed = local()
        val staged = closed.inspectZip(zip(files).inputStream())
        assertTrue(staged.offline)
        assertEquals(online, closed.previous(staged))
        assertThrows(PackError::class.java) { closed.take(staged) }
        assertArrayEquals(author.thumb, closed.preview(staged, staged.foods.single()))
        assertEquals(online, closed.sources().last())
        closed.discardCandidate()
        assertThrows(PackError::class.java) { closed.subscribe(staged) }
        assertFalse(folder.listFiles()!!.any { it.extension == "zip" })

        val candidate = closed.inspectZip(zip(files).inputStream())
        assertEquals(staged, closed.subscribe(candidate).last())
        val offline = local()
        val saved = offline.sources().last()
        assertEquals(staged, saved)
        assertThrows(PackError::class.java) { offline.refresh(saved) }
        assertArrayEquals(author.pack, offline.take(saved))
        assertArrayEquals(author.thumb, offline.preview(saved, saved.foods.single()))
        val resumed = open()
        assertEquals(online, resumed.subscribe(resumed.inspect(endpoint)).last())
        assertFalse(folder.listFiles()!!.any { it.extension == "zip" })
        assertTrue(dish !in requests)
    }

    @Test fun validateWholeArchiveAndKeepThePreviousCopyWhenTheReplacementIsDamaged() {
        val data = zip(files)
        val feed = local()
        val first = feed.subscribe(feed.inspectZip(data.inputStream())).last()
        val central = data.toString(Charsets.ISO_8859_1).indexOf("PK\u0001\u0002")
        val before = folder.listFiles()!!.toSet()
        for (bad in listOf(
                zip(files - "thumb-coffee.webp"),
                zip(files + ("../thumb-coffee.webp" to author.thumb)),
                zip(files + ("unknown" to author.thumb)),
                zip(files + ("thumb-coffee.webp" to ByteArray(512 * 1024 + 1))),
                zip(files + ("dish-coffee-1.0.0.sypack" to ByteArray(author.pack.size))),
                zip(files + ("thumb-coffee.webp" to ByteArray(author.thumb.size))),
                data.copyOf(data.size - 1), data + data,
                data.clone().apply { this[central + 41] = 0xa0.toByte() },
                data.clone().apply { this[central + 42]++ },
                data.clone().apply { this[central + 16]++ },
            )) {
            assertThrows(PackError::class.java) { feed.inspectZip(bad.inputStream()) }
            assertEquals(before, folder.listFiles()!!.toSet())
            assertEquals(first, feed.sources().last())
        }
        assertArrayEquals(author.pack, local().take(first))
    }

    @Test fun cancellationAndProcessRestartReclaimOnlyAbandonedCopies() {
        val phone = open()
        phone.inspect(endpoint)
        phone.discardCandidate()
        assertTrue(folder.listFiles()!!.isEmpty())
        val stored = phone.subscribe(phone.inspectZip(zip(files).inputStream())).last()
        val committed = folder.listFiles()!!.toSet()
        phone.inspectZip(zip(files).inputStream())
        assertTrue(folder.listFiles()!!.size > committed.size)
        val restarted = local()
        assertArrayEquals(author.pack, restarted.take(stored))
        assertEquals(committed, folder.listFiles()!!.toSet())
        val interrupted = object : InputStream() {
            override fun read(): Int = throw java.util.concurrent.CancellationException()
        }
        assertThrows(java.util.concurrent.CancellationException::class.java) { restarted.inspectZip(interrupted) }
        assertEquals(committed, folder.listFiles()!!.toSet())
        restarted.unsubscribe(stored)
        assertFalse(folder.listFiles()!!.any { it.extension == "zip" })
    }

    @Test fun corruptCacheNeverSilentlySubscribesToASelfReportedAddress() {
        val phone = open()
        val campus = phone.subscribe(phone.inspect(endpoint)).last()
        folder.listFiles()!!.single { it.extension == "json" }.writeText("broken")
        val after = open()
        assertTrue(after.sources().single().official)
        assertThrows(PackError::class.java) { after.refresh(campus) }
        assertEquals(campus, after.subscribe(after.inspect(endpoint)).last())
        assertEquals(campus, local().sources().last())
    }

    @Test fun aDifferentAddressWithTheSameNamesRequiresAConfirmedSwitchAndSurvivesRestart() {
        val phone = open()
        val first = phone.subscribe(phone.inspect(endpoint)).last()
        assertEquals(endpoint, first.subscriptionId)
        val mirror = "https://other.test/campus/shiyun-index.json"
        server[mirror] = author.encode(author.catalog("campus", 2, "1.0.1"))
        val staged = phone.inspect(mirror)
        assertEquals(first, phone.sources().last())
        assertEquals(first, phone.previous(staged))
        assertThrows(PackError::class.java) { phone.take(staged) }
        assertThrows(PackError::class.java) { phone.refresh(staged) }
        phone.discardCandidate()
        assertEquals(first, local().sources().last())
        val next = phone.inspect(mirror)
        assertThrows(PackError::class.java) { phone.subscribe(staged) }
        val changed = phone.subscribe(next).last()
        assertEquals(mirror, changed.endpoint)
        assertEquals(first.subscriptionId, changed.subscriptionId)
        assertEquals(changed, local().sources().last())
        assertThrows(PackError::class.java) { phone.refresh(first) }
        val localDish = MarketInstalled("campus:food/coffee", "1.0.0", "咖啡", first.subscriptionId, true, false, "食堂")
        assertNotNull(MarketRow(localDish.id, changed, changed.foods.single(), localDish).offer)
        requests.clear()
        phone.refresh(changed)
        assertEquals(listOf(mirror), requests)
        phone.unsubscribe(changed)
        server[endpoint] = server.getValue(mirror)
        val restart = open()
        val rejoin = restart.inspect(endpoint)
        assertEquals(changed, restart.previous(rejoin))
        assertEquals(1, restart.sources().size)
    }

    @Test fun anotherRepositoryCannotClaimOfficialStatusOrChangeAnAddressByEditingItsHomepage() {
        val phone = open()
        val official = phone.sources().single()
        val custom = "https://menu.test/mirror/shiyun-index.json"
        server[custom] = apk.encode(apk.catalog(revision = 2, version = "1.0.1")
            .put("homepage", MARKET_OFFICIAL))
        val candidate = phone.inspect(custom)
        assertEquals(official, phone.previous(candidate))
        assertFalse(candidate.official)
        assertEquals(custom, candidate.endpoint)
        assertEquals(official, local().sources().single())
        phone.discardCandidate()
        assertThrows(PackError::class.java) { phone.subscribe(candidate) }
        assertEquals(official, phone.sources().single())
    }

    @Test fun anApkUpgradeDoesNotSwitchBackFromAnApprovedMirrorOrEraseAnOfflineCatalog() {
        val phone = open()
        val mirror = "https://mirror.test/food/shiyun-index.json"
        val index = apk.encode(apk.catalog(revision = 2))
        server[mirror] = index
        val chosen = phone.subscribe(phone.inspect(mirror)).single()
        val updated = apk.encode(apk.catalog(revision = 3).apply {
            getJSONArray("foods").getJSONObject(0).put("featured", true)
        })
        fun restart() = MarketRepository(folder, { name ->
            if (name == "market/shiyun-index.json") updated.inputStream() else asset(name)
        }) { _, _ -> throw AssertionError("离线启动不应访问网络") }

        assertEquals(chosen, restart().sources().single())
        val imported = phone.inspectZip(zip(files + ("shiyun-index.json" to index)).inputStream())
        val confirmed = phone.subscribe(imported).single()
        val cold = restart()
        assertEquals(confirmed, cold.sources().single())
        assertTrue(confirmed.offline)
        assertArrayEquals(apk.pack, cold.take(confirmed))
    }

    @Test fun cancelledRefreshAfterLastResponseDoesNotCommitANewRevision() {
        val first = open()
        val current = first.subscribe(first.inspect(endpoint)).last()
        val replacement = author.encode(author.catalog("campus", 2))
        val feed = MarketRepository(folder, ::asset) { url, _ ->
            assertEquals(endpoint, url)
            object : java.io.ByteArrayInputStream(replacement) {
                override fun close() { Thread.currentThread().interrupt() }
            }
        }
        try {
            assertThrows(java.util.concurrent.CancellationException::class.java) { feed.refresh(current) }
        } finally {
            Thread.interrupted()
        }
        assertEquals(current, feed.sources().last())
        assertEquals(current, local().sources().last())
    }

    @Test fun registryChangesDoNotRefetchAnUnchangedPictureAndNewImagesWaitForTheirRow() {
        val feed = open()
        val candidate = feed.inspect(endpoint)
        assertEquals(listOf(endpoint), requests)
        assertArrayEquals(author.thumb, feed.preview(candidate, candidate.foods.single()))
        val first = feed.subscribe(candidate).last()
        repeat(5) { assertArrayEquals(author.thumb, feed.preview(first, first.foods.single())) }
        assertEquals(listOf(endpoint, image), requests)
        requests.clear()
        // 改了菜包版本、缩略图地址和目录版本，图片内容未变。
        val mirror = "https://cdn.test/new/thumb-coffee.webp"
        server[endpoint] = author.encode(author.catalog("campus", 2, "1.0.1").apply {
            getJSONArray("foods").getJSONObject(0).put("preview", mirror)
        })
        val same = feed.refresh(first).last()
        assertArrayEquals(author.thumb, feed.preview(same, same.foods.single()))
        assertArrayEquals(author.thumb, local().preview(same, same.foods.single()))
        assertEquals(listOf(endpoint), requests)
        requests.clear()
        val changed = "换了图".encodeToByteArray()
        server[image] = changed
        server[endpoint] = author.encode(author.catalog("campus", 3, "1.0.2").apply {
            getJSONArray("foods").getJSONObject(0).put("previewSha256", author.hash(changed))
        })
        val next = feed.refresh(same).last()
        assertNull(feed.preview(same, same.foods.single()))
        assertEquals(listOf(endpoint), requests)
        repeat(5) { assertArrayEquals(changed, feed.preview(next, next.foods.single())) }
        assertEquals(listOf(endpoint, image), requests)
        assertArrayEquals(changed, local().preview(next, next.foods.single()))
        assertEquals(1, folder.listFiles()!!.count { it.extension == "webp" })
    }

    @Test fun aCorruptOrTruncatedThumbnailCanBeRepairedButBadNetworkBytesAreNeverCached() {
        val feed = open()
        val source = feed.subscribe(feed.inspect(endpoint)).last()
        val item = source.foods.single()
        fun load() = feed.preview(source, item)
        assertNull(feed.preview(source, item.copy(preview = "https://other.test/thumb-coffee.webp")))
        for (bad in listOf(ByteArray(author.thumb.size), ByteArray(512 * 1024 + 1))) {
            server[image] = bad
            assertNull(load())
            assertFalse(folder.listFiles()!!.any { it.extension in setOf("webp", "part") })
        }
        server[image] = author.thumb
        assertArrayEquals(author.thumb, load())
        val cached = folder.listFiles()!!.single { it.extension == "webp" }
        cached.writeBytes(byteArrayOf(1))
        assertArrayEquals(author.thumb, load())
        assertArrayEquals(author.thumb, cached.readBytes())
        assertEquals(listOf(endpoint, image, image, image, image), requests)
    }

    @Test fun aFullOrBlockedCacheStillReturnsVerifiedBytesForTheVisibleRow() {
        val feed = open()
        val source = feed.subscribe(feed.inspect(endpoint)).last()
        val item = source.foods.single()
        val blocked = File(folder, "thumb-${item.previewSha256}.webp")
        assertTrue(blocked.mkdir())
        File(blocked, "occupied").writeText("occupied")
        assertArrayEquals(author.thumb, feed.preview(source, item))
        assertFalse(folder.listFiles()!!.any { it.extension == "part" })
        server[image] = byteArrayOf(1)
        assertNull(feed.preview(source, item))
    }

    @Test fun slowImageDoesNotBlockUnsubscribeOrReappearAfterIt() {
        val began = CountDownLatch(1)
        val release = CountDownLatch(1)
        val feed = MarketRepository(folder, ::asset) { url, _ ->
            if (url == image) {
                began.countDown()
                assertTrue(release.await(5, TimeUnit.SECONDS))
            }
            server.getValue(url).inputStream()
        }
        val source = feed.subscribe(feed.inspect(endpoint)).last()
        val io = Executors.newFixedThreadPool(2)
        try {
            val job = io.submit<ByteArray?> { feed.preview(source, source.foods.single()) }
            assertTrue(began.await(3, TimeUnit.SECONDS))
            io.submit { feed.unsubscribe(source) }.get(2, TimeUnit.SECONDS)
            release.countDown()
            assertNull(job.get(3, TimeUnit.SECONDS))
            assertFalse(folder.listFiles()!!.any { it.extension in setOf("webp", "part") })
        } finally {
            release.countDown()
            io.shutdownNow()
        }
    }

    @Test fun simultaneousDetailAndCardShareOneTransfer() {
        val count = AtomicInteger()
        val gate = CountDownLatch(1)
        val feed = MarketRepository(folder, ::asset) { url, _ ->
            if (url == image) count.incrementAndGet()
            server.getValue(url).inputStream()
        }
        val source = feed.subscribe(feed.inspect(endpoint)).last()
        assertEquals(0, count.get())
        val io = Executors.newFixedThreadPool(3)
        try {
            val jobs = List(3) { io.submit<ByteArray?> {
                gate.await()
                feed.preview(source, source.foods.single())
            } }
            gate.countDown()
            jobs.forEach { assertArrayEquals(author.thumb, it.get(3, TimeUnit.SECONDS)) }
            assertEquals(1, count.get())
        } finally {
            gate.countDown()
            io.shutdownNow()
        }
    }

    private fun MarketFeed.take(source: MarketSource): ByteArray {
        val file = download(source, source.foods.single()).file
        return try { file.readBytes() } finally { assertTrue(file.delete()) }
    }

    @Test fun apkAvailabilitySurvivesAChangedFeaturedListZipSwitchAndColdRead() {
        val feed = open()
        val original = feed.sources().single()
        assertTrue(original.foods.single().bundled)
        assertTrue(original.local(original.foods.single()))
        assertArrayEquals(apk.pack, local().take(original))

        // 发布者撤出精选不移除 APK 里的原件；远端 URL 也不是本机文件名。
        val index = apk.encode(apk.catalog(revision = 2).apply {
            getJSONArray("foods").getJSONObject(0).put("url", "https://cdn.test/v1/dish-coffee-1.0.0.sypack")
        })
        server[original.endpoint] = index
        val refreshed = feed.refresh(original).single()
        assertFalse(refreshed.foods.single().featured)
        assertTrue(refreshed.foods.single().bundled)
        assertArrayEquals(apk.pack, local().take(refreshed))
        assertEquals(listOf(original.endpoint), requests)

        val copy = feed.inspectZip(zip(files + ("shiyun-index.json" to index)).inputStream())
        assertTrue(copy.foods.single().bundled)
        assertTrue(copy.offline)
        assertEquals(copy, feed.subscribe(copy).single())
        assertEquals(copy, local().sources().single())
        assertArrayEquals(apk.pack, local().take(copy))
        assertEquals(refreshed, feed.subscribe(feed.inspect(original.endpoint)).single())
        assertEquals(refreshed, local().sources().single())
    }

    @Test fun featuredOnTheServerOrAClaimByTheCallerCannotGrantAccessToApkFiles() {
        val feed = open()
        val original = feed.sources().single()
        val future = apk.catalog(revision = 2, version = "1.0.1").apply {
            getJSONArray("foods").getJSONObject(0).put("featured", true)
        }
        server[original.endpoint] = apk.encode(future)
        val next = feed.refresh(original).single()
        val item = next.foods.single()
        assertTrue(item.featured)
        assertFalse(next.local(item))
        assertThrows(PackError::class.java) { feed.download(next, item.copy(bundled = true)) }
        val url = original.endpoint.substringBeforeLast('/') + "/" + item.url
        server[url] = apk.pack
        requests.clear()
        assertArrayEquals(apk.pack, feed.take(next))
        assertEquals(listOf(url), requests)
        future.getJSONArray("foods").getJSONObject(0).put("bundled", true)
        server[original.endpoint] = apk.encode(future.put("revision", 3))
        assertThrows(PackError::class.java) { feed.refresh(next) }
        val other = feed.inspect(endpoint)
        assertFalse(other.local(other.foods.single()))
    }

    @Test fun offlineRestartAndUnsubscribeCannotResetRevisionOrRemovedDishVersion() {
        val feed = open()
        val earlier = author.encode(author.catalog("campus", 2, "1.1.0"))
        server[endpoint] = earlier
        val original = feed.subscribe(feed.inspect(endpoint)).last()
        val cold = open()
        for (bad in listOf(
                author.encode(author.catalog("shiyun", 3)),
                author.encode(author.catalog("changed", 3)), author.encode(author.catalog("campus", 1, "1.1.0")),
                author.encode(author.catalog("campus", 2, "1.1.0").put("name", "改名")),
                author.encode(author.catalog("campus", 3, "1.0.0")),
                author.encode(author.catalog("campus", 3, "1.1.0", "另一杯".encodeToByteArray())),
            )) {
            server[endpoint] = bad
            assertThrows(PackError::class.java) { cold.refresh(original) }
            assertEquals(original, cold.sources().last())
        }
        server.remove(endpoint)
        assertThrows(PackError::class.java) { cold.refresh(original) }
        assertEquals(original, local().sources().last())
        server[endpoint] = author.catalog("campus", 3).toString().replace("coffee", "tea").encodeToByteArray()
        val next = cold.refresh(original).last()
        assertEquals("campus:food/tea", next.foods.single().id)
        cold.unsubscribe(next)
        val again = open()
        for (bad in listOf(earlier,
                author.encode(author.catalog("campus", 4, "1.0.0")),
                author.encode(author.catalog("campus", 4, "1.1.0", "另一杯".encodeToByteArray())))) {
            server[endpoint] = bad
            assertThrows(PackError::class.java) { again.inspect(endpoint) }
        }
        server[endpoint] = author.encode(author.catalog("campus", 4, "1.2.0"))
        assertEquals("1.2.0", again.subscribe(again.inspect(endpoint)).last().foods.single().version)
        assertThrows(PackError::class.java) { again.take(original) }
    }

    @Test fun onlyCompleteCompatibleBytesCanLeaveTheStagingArea() {
        val feed = open()
        val source = feed.subscribe(feed.inspect(endpoint)).last()
        val item = source.foods.single()
        val before = folder.listFiles()!!.toSet()
        for (bad in listOf(author.pack.dropLast(1).toByteArray(), author.pack + 1, ByteArray(author.pack.size))) {
            server[dish] = bad
            assertThrows(PackError::class.java) { feed.take(source) }
            assertEquals(before, folder.listFiles()!!.toSet())
        }
        val future = author.catalog("campus", 2).apply { getJSONArray("foods").getJSONObject(0).put("minFormat", 2) }
        server[endpoint] = author.encode(future)
        val updated = feed.refresh(source).last()
        requests.clear()
        assertThrows(PackError::class.java) { feed.take(updated) }
        assertThrows(PackError::class.java) { feed.download(updated, item) }
        assertThrows(PackError::class.java) { feed.download(updated, item.copy(url = "https://other.test/dish.sypack")) }
        assertTrue(requests.isEmpty())
    }

    @Test fun browseWithoutNetworkConfirmBeforeSubscribeAndDownloadOnlyTheSelectedItem() {
        val feed = open()
        val builtIn = feed.sources().single()
        assertTrue(builtIn.official)
        assertArrayEquals(apk.thumb, feed.preview(builtIn, builtIn.foods.single()))
        assertArrayEquals(apk.pack, feed.take(builtIn))
        assertTrue(requests.isEmpty())

        val candidate = feed.inspect(endpoint)
        assertEquals("campus", candidate.namespace)
        assertEquals(listOf(builtIn), feed.sources())
        assertArrayEquals(author.thumb, feed.preview(candidate, candidate.foods.single()))
        assertThrows(PackError::class.java) { feed.take(candidate) }
        assertThrows(PackError::class.java) { feed.subscribe(candidate.copy(author = "其他人")) }
        feed.discardCandidate()
        assertThrows(PackError::class.java) { feed.subscribe(candidate) }
        val current = feed.subscribe(feed.inspect(endpoint))
        assertEquals(listOf(builtIn, candidate), current)
        assertArrayEquals(author.thumb, feed.preview(candidate, candidate.foods.single()))
        val offline = local()
        assertEquals(current, offline.sources())
        assertArrayEquals(author.thumb, offline.preview(candidate, candidate.foods.single()))
        assertTrue(dish !in requests)
        requests.clear()
        assertArrayEquals(author.pack, feed.take(candidate))
        assertEquals(listOf(dish), requests)
        assertEquals(listOf(builtIn), feed.unsubscribe(candidate))
        assertEquals(listOf(builtIn), local().sources())
        assertThrows(PackError::class.java) { feed.take(candidate) }
        assertThrows(PackError::class.java) { feed.unsubscribe(builtIn) }
    }
}
