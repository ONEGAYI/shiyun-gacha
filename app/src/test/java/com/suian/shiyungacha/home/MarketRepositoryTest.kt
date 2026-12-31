package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class MarketRepositoryTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "market")
    private val apk = MarketFixture()
    private val author = MarketFixture(17)
    private val official = apk.sign(apk.catalog().apply { getJSONArray("foods").getJSONObject(0).put("featured", true) })
    private val assets = mapOf(
        "market/shiyun-index.json" to official, "market/thumb-coffee.webp" to apk.thumb,
        "market/dish-coffee-1.0.0.sypack" to apk.pack,
    )
    private val endpoint = "https://menu.test/campus/shiyun-index.json"
    private val image = "https://menu.test/campus/thumb-coffee.webp"
    private val dish = "https://menu.test/campus/dish-coffee-1.0.0.sypack"
    private val requests = mutableListOf<String>()
    private val server = mutableMapOf(
        endpoint to author.sign(author.catalog("campus")), image to author.thumb, dish to author.pack,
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

    @Test fun sameSignedCatalogSwitchesFromOnlineToPrivateZipAndBackWithoutAPackageRequest() {
        val feed = open()
        val online = feed.subscribe(feed.inspect(endpoint)).last()
        val closed = local()
        val staged = closed.inspectZip(zip(files).inputStream())
        assertTrue(staged.offline)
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

    @Test fun corruptCacheDoesNotInvalidateTheApkOrLetASecondKeyTakeOverTheNamespace() {
        val phone = open()
        val campus = phone.subscribe(phone.inspect(endpoint)).last()
        folder.listFiles()!!.single { it.extension == "json" }.writeText("broken")
        val after = open()
        assertTrue(after.sources().single().official)
        server[endpoint] = apk.sign(apk.catalog("campus", 2))
        assertThrows(PackError::class.java) { after.inspect(endpoint) }
        server[endpoint] = author.sign(author.catalog("campus"))
        assertEquals(campus, after.subscribe(after.inspect(endpoint)).last())
        assertEquals(campus, local().sources().last())
    }

    @Test fun cancelledRefreshAfterLastResponseDoesNotCommitANewRevision() {
        val first = open()
        val current = first.subscribe(first.inspect(endpoint)).last()
        val replacement = "新图".encodeToByteArray()
        server[endpoint] = author.sign(author.catalog("campus", 2).apply {
            getJSONArray("foods").getJSONObject(0).put("previewSha256", author.hash(replacement))
        })
        val feed = MarketRepository(folder, ::asset) { url, _ ->
            if (url != image) server.getValue(url).inputStream()
            else object : java.io.ByteArrayInputStream(replacement) {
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
        val index = apk.sign(apk.catalog(revision = 2).apply {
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
        server[original.endpoint] = apk.sign(future)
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
        server[original.endpoint] = apk.sign(future.put("revision", 3))
        assertThrows(PackError::class.java) { feed.refresh(next) }
        val other = feed.inspect(endpoint)
        assertFalse(other.local(other.foods.single()))
    }

    @Test fun offlineRestartAndUnsubscribeCannotResetKeyRevisionOrRemovedDishVersion() {
        val feed = open()
        val signed = author.sign(author.catalog("campus", 2, "1.1.0"))
        server[endpoint] = signed
        val original = feed.subscribe(feed.inspect(endpoint)).last()
        val cold = open()
        val other = MarketFixture(99)
        for (bad in listOf(
                other.sign(other.catalog("campus", 3)), author.sign(author.catalog("shiyun", 3)),
                author.sign(author.catalog("changed", 3)), author.sign(author.catalog("campus", 1, "1.1.0")),
                author.sign(author.catalog("campus", 2, "1.1.0").put("name", "改名")),
                author.sign(author.catalog("campus", 3, "1.0.0")),
                author.sign(author.catalog("campus", 3, "1.1.0", "另一杯".encodeToByteArray())),
            )) {
            server[endpoint] = bad
            assertThrows(PackError::class.java) { cold.refresh(original) }
            assertEquals(original, cold.sources().last())
        }
        server.remove(endpoint)
        assertThrows(PackError::class.java) { cold.refresh(original) }
        assertEquals(original, local().sources().last())
        server[endpoint] = author.sign(author.catalog("campus", 3).toString().replace("coffee", "tea"))
        val next = cold.refresh(original).last()
        assertEquals("campus:food/tea", next.foods.single().id)
        cold.unsubscribe(next)
        val again = open()
        for (bad in listOf(signed, other.sign(other.catalog("campus", 4)),
                author.sign(author.catalog("campus", 4, "1.0.0")),
                author.sign(author.catalog("campus", 4, "1.1.0", "另一杯".encodeToByteArray())))) {
            server[endpoint] = bad
            assertThrows(PackError::class.java) { again.inspect(endpoint) }
        }
        server[endpoint] = author.sign(author.catalog("campus", 4, "1.2.0"))
        assertEquals("1.2.0", again.subscribe(again.inspect(endpoint)).last().foods.single().version)
        assertThrows(PackError::class.java) { again.take(original) }
    }

    @Test fun onlyCompleteCompatibleSignedBytesCanLeaveTheStagingArea() {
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
        server[endpoint] = author.sign(future)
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
