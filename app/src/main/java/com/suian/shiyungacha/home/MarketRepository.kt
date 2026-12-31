package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.IOException
import java.io.InputStream
import java.net.URI
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.security.MessageDigest
import java.util.UUID
import java.util.concurrent.CancellationException

private const val NO_SOURCE = "来源已更改，请重新选择餐品"
private const val LOCAL_ERROR = "未能保存餐品来源，请检查手机存储空间"
private const val NETWORK_ERROR = "无法读取餐品目录，请检查网络或导入离线 ZIP"
private const val RECORD_LIMIT = 4 * 1024 * 1024L
private const val RETIRED_LIMIT = 4096
private val recordName = Regex("""source-(${PackSchema.SEG})\.json""")
private val archiveName = Regex("""offline-[a-f0-9-]{36}\.zip""")
private val thumbName = Regex("""thumb-[0-9a-f]{64}\.webp""")
private val stagingName = Regex("""(?:source|dish|thumb)-[0-9-]+\.part""")
private data class ThumbStamp(val bytes: Long, val modified: Long)

private data class Release(val version: String, val sha256: String, val bytes: Long)

private data class Edition(
    val source: MarketSource, val indexBytes: ByteArray, val subscribed: Boolean = true,
    val retired: Map<String, Release> = emptyMap(), val archive: File? = null,
) {
    /** 下架不撤销 ID、版本和文件的绑定。重上架也必须遵守原来的单菜版本。 */
    fun advance(next: MarketSource): Map<String, Release> {
        if (source.subscriptionId != next.subscriptionId || source.namespace != next.namespace) throw PackError(NO_SOURCE)
        if (next.revision < source.revision) throw PackError("这个目录比本机的旧，请换用较新版本")
        if (next.revision == source.revision && source.copy(endpoint = next.endpoint, offline = next.offline) != next)
            throw PackError("同一版本的目录内容发生变化，请核对来源")
        val known = retired.toMutableMap()
        source.foods.associateTo(known) { it.id to Release(it.version, it.sha256, it.bytes) }
        for (item in next.foods) {
            val last = known.remove(item.id) ?: continue
            if (!PackSchema.meets(item.version, last.version)) throw PackError("${item.name} 的版本比上次低")
            if (item.version == last.version && (item.sha256 != last.sha256 || item.bytes != last.bytes))
                throw PackError("${item.name} 的同版本文件与上次不符")
        }
        if (known.size > RETIRED_LIMIT) throw PackError("来源的历史餐品数量超出上限")
        return known
    }
}

/** 启动只读本机目录；查看在线来源时按需读取预览，订阅、刷新和安装均需用户主动操作。 */
internal class MarketRepository(
    private val folder: File,
    private val asset: (String) -> InputStream,
    private val fetch: MarketFetch,
) : MarketFeed {
    constructor(folder: File, asset: (String) -> InputStream) : this(folder, asset, MarketHttp())

    private val official by lazy { readOfficialMarket(asset) }
    private val bundledItems by lazy { official.foods.associateBy { it.id } }
    private val saved by lazy { load() }
    private var pending: Edition? = null
    private val verified = mutableMapOf<File, ThumbStamp>()
    private val thumbLoads = Array(32) { Any() }

    /** 精选只以 APK 为准。界面和实际读取都比对同一个原件，不采信远端或调用者声称的随附状态。 */
    private fun bundledCopy(item: MarketItem) = bundledItems[item.id]?.takeIf {
        it.featured && it.version == item.version && it.sha256 == item.sha256 && it.bytes == item.bytes
    }

    private fun MarketSource.withAvailability(): MarketSource {
        if (!builtIn || subscriptionId != this@MarketRepository.official.subscriptionId) return this
        return copy(foods = foods.map { it.copy(bundled = bundledCopy(it) != null) })
    }

    private fun load(): MutableMap<String, Edition> = marketRead(LOCAL_ERROR) {
        if (!folder.isDirectory && !folder.mkdirs()) throw PackError(LOCAL_ERROR)
        val loaded = linkedMapOf(official.namespace to Edition(official, byteArrayOf()))
        val files = requireNotNull(folder.listFiles())
        for (file in files.sortedBy { it.name }) {
            val namespace = recordName.matchEntire(file.name)?.groupValues?.get(1) ?: continue
            try {
                val data = file.inputStream().use { ArchiveJson(it.marketBytes(RECORD_LIMIT), 8, RETIRED_LIMIT).read() }
                val indexBytes = data.getString("index").encodeToByteArray()
                val endpoint = data.getString("endpoint").let { if (it.isEmpty()) it else marketEndpoint(it) }
                val id = data.getString("subscriptionId")
                require(id == "zip:$namespace" || marketEndpoint(id) == id)
                val source = readMarketIndex(indexBytes, endpoint, offline = endpoint.isEmpty())
                    .copy(subscriptionId = id).withAvailability()
                require(file == location(source))
                val subscribed = data.get("subscribed") as Boolean
                val archive = data.optString("archive").takeIf { it.isNotEmpty() }?.let {
                    require(archiveName.matches(it))
                    File(folder, it)
                }
                require((source.offline && subscribed) == (archive != null))
                if (source.builtIn) {
                    require(subscribed && id == official.subscriptionId)
                    // APK 更新只能推进自己的默认目录，不能覆盖用户确认过的其他仓库或离线 ZIP。
                    if (source.official) loaded.getValue(namespace).advance(source)
                }
                val old = data.getJSONArray("retired")
                val retired = buildMap {
                    repeat(old.length()) { i ->
                        val row = old.getJSONObject(i)
                        put(row.getString("id"), Release(row.getString("version"), row.getString("sha256"), row.getLong("bytes")))
                    }
                }
                loaded[namespace] = Edition(source, indexBytes, subscribed, retired, archive)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                // 单个缓存损坏时其他来源仍可用，官方始终能退回 APK。
            }
        }
        // 上次进程可能在确认或丢弃前退出。只回收没有生效目录引用的自有暂存文件。
        val archives = loaded.values.mapNotNullTo(hashSetOf()) { it.archive }
        for (file in files) {
            if (stagingName.matches(file.name) || archiveName.matches(file.name) && file !in archives) file.delete()
        }
        pruneThumbnails(loaded.values)
        loaded
    }

    private fun pruneThumbnails(editions: Collection<Edition>) {
        val keep = hashSetOf<File>()
        for (edition in editions) {
            if (!edition.subscribed || edition.source.offline) continue
            for (item in edition.source.foods) {
                if (bundledItems[item.id]?.previewSha256 != item.previewSha256) keep.add(picture(item))
            }
        }
        verified.keys.retainAll(keep)
        for (file in folder.listFiles().orEmpty()) {
            if (thumbName.matches(file.name) && file !in keep) file.delete()
        }
    }

    private fun location(source: MarketSource) = File(folder, "source-${source.namespace}.json")

    /** 目录与订阅开关同一提交点；取消订阅保留身份，安装的菜由 PackStore 独立管理。 */
    private fun save(edition: Edition) = marketRead(LOCAL_ERROR) {
        if (Thread.currentThread().isInterrupted) throw CancellationException()
        val source = edition.source
        val retired = JSONArray()
        for ((id, last) in edition.retired) {
            retired.put(JSONObject().put("id", id).put("version", last.version)
                .put("sha256", last.sha256).put("bytes", last.bytes))
        }
        val data = JSONObject().put("endpoint", source.endpoint).put("subscribed", edition.subscribed)
            .put("archive", edition.archive?.name.orEmpty())
            .put("subscriptionId", source.subscriptionId)
            .put("index", edition.indexBytes.decodeToString()).put("retired", retired).toString().encodeToByteArray()
        require(data.size <= RECORD_LIMIT)
        val temp = File.createTempFile("source-", ".part", folder)
        try {
            temp.outputStream().use { out ->
                out.write(data)
                out.fd.sync()
            }
            if (Thread.currentThread().isInterrupted) throw CancellationException()
            Files.move(temp.toPath(), location(source).toPath(),
                StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
            val previous = saved.put(source.namespace, edition)
            if (previous?.archive != edition.archive) previous?.archive?.delete()
            pruneThumbnails(saved.values)
        } finally {
            temp.delete()
        }
    }

    @Synchronized override fun sources() = saved.values.filter { it.subscribed }.map { it.source }

    private fun current(source: MarketSource): Edition =
        saved[source.namespace]?.takeIf { it.subscribed && it.source == source } ?: throw PackError(NO_SOURCE)

    // 同名目录只能预览，不会自动取代已有来源。显式确认后沿用原订阅，才能逐菜更新已装内容。
    private fun bindCandidate(index: MarketSource): MarketSource {
        val old = saved[index.namespace]?.source
        if (!index.offline && saved.values.any {
                it.source.endpoint == index.endpoint && it.source.namespace != index.namespace
            }) throw PackError("这个地址的餐品命名空间已改变，请核对仓库")
        return index.copy(subscriptionId = old?.subscriptionId ?: index.subscriptionId).withAvailability()
    }

    @Synchronized override fun previous(candidate: MarketSource): MarketSource? =
        saved[candidate.namespace]?.source

    private fun check(source: MarketSource) = saved[source.namespace]?.advance(source).orEmpty()

    private fun online(endpoint: String, previous: MarketSource? = null): Edition = marketRead(NETWORK_ERROR) {
        val indexBytes = fetch.open(endpoint, MARKET_INDEX_LIMIT).use { it.marketBytes(MARKET_INDEX_LIMIT) }
        val source = bindCandidate(readMarketIndex(indexBytes, endpoint))
        if (previous != null && (source.namespace != previous.namespace || source.endpoint != previous.endpoint))
            throw PackError(NO_SOURCE)
        Edition(source, indexBytes, retired = check(source))
    }

    @Synchronized override fun inspect(address: String): MarketSource {
        discardCandidate()
        val edition = online(marketEndpoint(address))
        pending = edition
        return edition.source
    }

    @Synchronized override fun inspectZip(input: InputStream): MarketSource = marketRead("无法读取离线 ZIP，请检查文件和手机存储空间") {
        discardCandidate()
        val archive = File(folder, "offline-${UUID.randomUUID()}.zip")
        try {
            input.use {
                sources()
                archive.outputStream().use { out ->
                    it.copyMarket(out, MARKET_ZIP_LIMIT)
                    out.fd.sync()
                }
            }
            val (catalog, indexBytes) = MarketDownload.inspect(archive)
            val source = bindCandidate(catalog)
            pending = Edition(source, indexBytes, retired = check(source), archive = archive)
            source
        } finally {
            if (pending == null) archive.delete()
        }
    }

    @Synchronized override fun discardCandidate() {
        val candidate = pending ?: return
        pending = null
        if (candidate.archive != null) candidate.archive.delete() else pruneThumbnails(saved.values)
    }

    @Synchronized override fun subscribe(candidate: MarketSource): List<MarketSource> {
        val edition = pending?.takeIf { it.source === candidate } ?: throw PackError("请先预览来源")
        save(edition.copy(retired = check(candidate)))
        pending = null
        return sources()
    }

    @Synchronized override fun unsubscribe(source: MarketSource): List<MarketSource> {
        if (source.builtIn) throw PackError("请保留内置订阅，可更换地址或导入离线 ZIP")
        save(current(source).copy(subscribed = false, archive = null))
        return sources()
    }

    @Synchronized override fun refresh(source: MarketSource): List<MarketSource> {
        current(source)
        if (source.offline) throw PackError("请重新导入离线 ZIP，或添加同一来源的在线地址")
        save(online(source.endpoint, source))
        return sources()
    }

    private fun resolve(source: MarketSource, path: String) = URI(source.endpoint).resolve(path).toString()
    private fun picture(item: MarketItem) = File(folder, "thumb-${item.previewSha256}.webp")

    private fun InputStream.thumb(item: MarketItem) = marketBytes(MARKET_THUMB_LIMIT).also {
        require(it.isNotEmpty() && MessageDigest.getInstance("SHA-256").digest(it).marketHex() == item.previewSha256)
    }

    private inline fun optionalPreview(read: () -> ByteArray?): ByteArray? = try {
        read()
    } catch (e: CancellationException) {
        throw e
    } catch (_: Exception) {
        null // 预览不可读时仍可按菜名找菜。
    }

    /** 只有当前目录中的条目可以发起请求。预览候选、换源、取消订阅都可能与读图并发。 */
    private fun previewEdition(source: MarketSource): Edition =
        pending?.takeIf { it.source == source } ?: current(source)

    private fun File.stamp() = ThumbStamp(length(), lastModified())

    // 新下载的文件已验过。冷启动后也只在第一次用到或文件变动时复核，不扫目录算摘要。
    private fun cached(item: MarketItem): ByteArray? {
        val file = picture(item)
        val stamp = file.stamp()
        if (stamp.bytes !in 1..MARKET_THUMB_LIMIT) return null
        return optionalPreview {
            if (verified[file] == stamp) file.inputStream().use { it.marketBytes(MARKET_THUMB_LIMIT) }
            else file.inputStream().use { it.thumb(item) }.also { verified[file] = stamp }
        }
    }

    // 不占用来源锁等待网络。提交前再次检查来源，防止已退订、旧版或取消的候选留下缓存。
    private fun fetchPicture(source: MarketSource, item: MarketItem): ByteArray {
        val bytes = fetch.open(resolve(source, item.preview), MARKET_THUMB_LIMIT).use { it.thumb(item) }
        if (Thread.currentThread().isInterrupted) throw CancellationException()
        try {
            persistPicture(source, item, bytes)
        } catch (_: IOException) {
            // 磁盘空间不足时仍可展示已校验的图片；来源撤销和取消不能降级为成功。
            if (Thread.currentThread().isInterrupted) throw CancellationException()
            synchronized(this) { previewEdition(source) }
        }
        return bytes
    }

    private fun persistPicture(source: MarketSource, item: MarketItem, bytes: ByteArray) {
        val tmp = File.createTempFile("thumb-", ".part", folder)
        try {
            tmp.writeBytes(bytes)
            synchronized(this) {
                if (Thread.currentThread().isInterrupted) throw CancellationException()
                previewEdition(source)
                val file = picture(item)
                Files.move(tmp.toPath(), file.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
                verified[file] = file.stamp()
            }
        } finally {
            tmp.delete()
        }
    }

    override fun preview(source: MarketSource, item: MarketItem): ByteArray? = optionalPreview {
        val edition = synchronized(this) {
            previewEdition(source).also { require(item in it.source.foods) }
        }
        // APK 构建和离线 ZIP 入库已经逐件校验，私有只读副本不必每次解码都重算。
        if (edition.archive != null) return@optionalPreview MarketDownload.read(edition.archive, item.preview) {
            it.marketBytes(MARKET_THUMB_LIMIT)
        }
        val builtIn = bundledItems[item.id]
        if (builtIn?.previewSha256 == item.previewSha256) {
            return@optionalPreview asset("market/" + builtIn.preview.substringAfterLast('/')).use {
                it.marketBytes(MARKET_THUMB_LIMIT)
            }
        }
        // 同一张图的列表、详情请求排在一起。只在缺图时等待，不为每道菜常驻一个锁。
        val lane = thumbLoads[Math.floorMod(item.previewSha256.hashCode(), thumbLoads.size)]
        synchronized(lane) {
            if (Thread.currentThread().isInterrupted) throw CancellationException()
            synchronized(this) {
                previewEdition(source)
                cached(item)
            } ?: fetchPicture(source, item)
        }
    }

    @Synchronized override fun download(source: MarketSource, item: MarketItem): MarketFile =
        marketRead("下载未完成，请检查网络、手机存储或改用离线 ZIP") {
            val edition = current(source)
            if (item !in source.foods) throw PackError(NO_SOURCE)
            if (!item.compatible) throw PackError("请升级应用后再下载这道菜")
            val bundled = bundledCopy(item)
            val file = File.createTempFile("dish-", ".part", folder)
            try {
                file.outputStream().use { out ->
                    fun copy(input: InputStream) = input.copyVerified(item.bytes, item.sha256, out)
                    when {
                        edition.archive != null -> MarketDownload.read(edition.archive, item.url, ::copy)
                        bundled != null -> asset("market/" + bundled.url.substringAfterLast('/')).use(::copy)
                        else -> fetch.open(resolve(source, item.url), item.bytes).use(::copy)
                    }
                }
                MarketFile(source, item, file)
            } catch (e: Exception) {
                file.delete()
                throw e
            }
        }
}
