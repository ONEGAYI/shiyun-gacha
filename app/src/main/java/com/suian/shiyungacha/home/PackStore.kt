package com.suian.shiyungacha

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.Closeable
import java.io.File
import java.io.InputStream
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.util.UUID

/** 只释放待确认的暂存文件；查看本地上一版不拥有该副本。 */
internal class PackReview internal constructor(val pack: ResourcePack, val base: PackLibrary) : Closeable {
    val comparison = base.installed[pack.manifest.id]?.let { PackComparison(base, it, pack) }
    val rollback = base.previous[pack.manifest.id] == pack.file
    override fun close() { if (!rollback) pack.file.delete() }
}

/** 文件的增减与真正切换的资源分别统计。版本改变还可能让别包的依赖满足或失效。 */
internal class PackComparison(base: PackLibrary, val old: ResourcePack, candidate: ResourcePack) {
    val next = base.inserting(candidate, null)
    val added = candidate.paths - old.paths
    val removed = old.paths - candidate.paths
    val changed = old.paths.intersect(candidate.paths).filterTo(linkedSetOf()) {
        it != "manifest.json" && !old.sameFile(it, candidate)
    }
    val effective = buildSet {
        val paths = base.layers.flatMapTo(mutableSetOf()) { it.paths } + added
        for (path in paths) {
            if (!path.startsWith("assets/")) continue
            val from = base.provider(path)
            val to = next.provider(path)
            if (from?.manifest?.id != to?.manifest?.id || (to === candidate && path in changed)) add(path)
        }
    }
}

/**
 * 索引是唯一提交点。B 版只有 时间戳-UUID.sypack；新文件带 pack- 前缀，
 * 第一次导入中断且尚无索引时也绝不把它当作旧版安装。所有文件名都由应用分配。
 */
private class PackIndex(private val folder: File) {
    private val index = File(folder, "index.json")
    // 随应用首次交付只做一次，不能把“用户已卸载”误当成“尚未安装”。
    var seeded = false
        private set
    // 只有 v2 索引有市场区；空数组同样代表已经交付，不能在重开时补回已移除的精选。
    var marketReady = false
        private set

    fun read(files: List<File>, load: (File) -> ResourcePack): PackLibrary {
        val archives = files.filter { it.extension == "sypack" }.associateBy { it.name }
        try {
            val data = if (index.exists()) JSONObject(index.readText()) else null
            if (data != null) require(data.getInt("version") in 1..2)
            seeded = data?.optBoolean("seeded") == true
            marketReady = data?.getInt("version") == 2
            val copies = data?.optJSONObject("copies")
            val failures = mutableListOf<String>()
            val recoverable = mutableListOf<ResourcePack>()
            val installed = mutableSetOf<String>()
            fun readCopy(name: String, label: String, expected: String?): ResourcePack? {
                try {
                    val file = archives[name] ?: throw PackError("找不到本机副本")
                    val pack = load(file)
                    val id = pack.manifest.id
                    if (expected != null && expected != id) throw PackError("包 ID 不符")
                    if (!installed.add(id)) throw PackError("重复的包 ID：$id")
                    return pack
                } catch (e: PackError) {
                    failures.add("$label：${e.message?.removePrefix("ZIP：")}")
                    return null
                }
            }
            fun packs(key: String, group: String): List<ResourcePack> {
                val names = data?.getJSONArray(key)
                val filenames = when {
                    names != null -> List(names.length()) { names.getString(it) }
                    key == "enabled" -> archives.keys.filterNot { it.startsWith("pack-") }.sortedDescending()
                    else -> emptyList()
                }
                return filenames.mapIndexedNotNull { i, name ->
                    require(name.endsWith(".sypack") && '/' !in name && '\\' !in name)
                    val info = copies?.optJSONObject(name)
                    val id = info?.getString("id")
                    val label = if (info == null) name else "${info.getString("name")}（$id）"
                    readCopy(name, "$label · $group 第 ${i + 1} 位", id)
                }
            }
            val enabled = packs("enabled", "已启用")
            val disabled = packs("disabled", "已停用")
            val previous = buildMap {
                val names = data?.optJSONObject("previous") ?: return@buildMap
                val current = (enabled + disabled).mapTo(hashSetOf()) { it.file }
                for (id in names.keys()) {
                    val file = archives[names.optString(id)] ?: continue
                    if (file in current) continue
                    if (id in installed) put(id, file)
                    else if (failures.isNotEmpty()) {
                        // 旧索引只用包 ID 标记上一版，当前版损坏时也能单独核实并保留它。
                        readCopy(file.name, "$id（上一版）", id)?.let { recoverable.add(it) }
                    }
                }
            }
            val market = if (marketReady) readMarketLayer(data!!.getJSONArray("market"), archives, failures, load)
                else MarketLayer()
            val damage = if (failures.isEmpty()) null else PackDamage(failures, recoverable)
            return PackLibrary(enabled, disabled, previous, damage, market)
        } catch (e: java.util.concurrent.CancellationException) {
            throw e
        } catch (e: PackError) {
            throw e
        } catch (_: Exception) {
            throw PackError("资源包索引或文件不完整，请检查本机存储后重试")
        }
    }

    fun save(next: PackLibrary, markSeeded: Boolean, markMarket: Boolean) {
        val data = JSONObject()
            .put("version", 1)
            .put("seeded", markSeeded)
            .put("enabled", JSONArray(next.packs.map { it.file.name }))
            .put("disabled", JSONArray(next.disabled.map { it.file.name }))
            // 即使私有副本的清单已读不出，也能让用户核对即将移除的包。旧版索引仍按文件名读。
            .put("copies", JSONObject(next.installed.values.associate {
                it.file.name to JSONObject().put("id", it.manifest.id).put("name", it.manifest.name)
            }))
            .put("previous", JSONObject(next.previous.mapValues { it.value.name }))
        if (markMarket) next.marketLayer.writeIndex(data)
        val temp = File.createTempFile("index-", ".part", folder)
        try {
            temp.outputStream().use { out ->
                out.write(data.toString().encodeToByteArray())
                out.fd.sync()
            }
            Files.move(temp.toPath(), index.toPath(), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
            seeded = markSeeded
            marketReady = markMarket
        } finally {
            temp.delete()
        }
    }
}

internal class PackStore private constructor(
    private val folder: File,
    val bundles: Map<BundledPack, BundledSource>,
    private val verifyImage: (String, ByteArray) -> Unit,
    private val marketAssets: MarketAssets? = null,
) {
    constructor(
        folder: File, bundled: (() -> InputStream)? = null,
        verifyImage: (String, ByteArray) -> Unit = PackImage::verify,
    ) : this(folder, bundled?.let { mapOf(BundledPack.BASE to BundledSource(null, it)) }.orEmpty(), verifyImage)

    fun bundle(pack: BundledPack) = bundles.entries.firstOrNull { it.key.id == pack.id }?.value
    val bundled get() = bundle(BundledPack.BASE)?.open

    companion object {
        fun marketFamily(folder: File, openAsset: (String) -> InputStream) =
            marketFamily(folder, openAsset, PackImage::verify)

        fun marketFamily(
            folder: File, openAsset: (String) -> InputStream, verifyImage: (String, ByteArray) -> Unit,
        ) = PackStore(folder, emptyMap(), verifyImage, MarketAssets(openAsset))

        /** 历史三包调用没有清单。现行家庭版只走 marketFamily。 */
        fun family(
            folder: File, openAsset: (String) -> InputStream,
            verifyImage: (String, ByteArray) -> Unit = PackImage::verify,
        ) = family(folder, BundledPack.legacy, openAsset, verifyImage)

        fun family(
            folder: File, declared: List<BundledPack>, openAsset: (String) -> InputStream,
            verifyImage: (String, ByteArray) -> Unit = PackImage::verify,
        ): PackStore {
            require(declared.isNotEmpty() && declared.distinctBy { it.id }.size == declared.size) {
                "随附包声明不能为空或含有重复 ID"
            }
            return PackStore(folder, declared.associateWith { pack ->
                BundledSource(pack.id) { openAsset(pack.path) }
            }, verifyImage)
        }
    }

    private val index = PackIndex(folder)
    private val firstDelivery get() = if (marketAssets != null) !index.marketReady else bundles.isNotEmpty() && !index.seeded
    @Volatile var published: PackLibrary? = null
        private set

    private val loading = Mutex()
    @Volatile var openFailure: Exception? = null
        private set
    val readyForMeal get() = published != null || openFailure != null

    /** 首页和首餐共用一次冷读。已有视图不等后台校验；失败只由设置页主动重试。 */
    suspend fun snapshot(retry: Boolean = false): PackLibrary? {
        if (!retry && readyForMeal) return published
        return loading.withLock {
            if (!readyForMeal || (retry && openFailure != null)) {
                openFailure = null
                withContext(Dispatchers.IO) {
                    try {
                        open()
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Exception) {
                        openFailure = e
                    }
                }
            }
            published
        }
    }

    @Synchronized
    fun open(): PackLibrary {
        val loaded = published ?: loadInstalled()
        if (!firstDelivery || loaded.damage != null) {
            published = loaded
            return loaded
        }
        try {
            return seed(loaded)
        } catch (error: java.io.IOException) {
            // 已读出的安装索引仍可用；不写交付标记，设置页可在同一进程重试。
            published = loaded
            val reason = (error as? PackError)?.message ?: "请检查存储空间后重新读取"
            throw PackError("随附资源包安装失败，仍用原菜品库。$reason")
        }
    }

    // 先校验全部新包，再一次切换索引。同 ID 的已装包（含停用项）只能由用户主动替换。
    private fun seed(loaded: PackLibrary): PackLibrary {
        if (marketAssets != null) return installMarket(loaded, marketAssets.featured())
        val staged = mutableListOf<PackReview>()
        try {
            for (source in bundles.values) {
                if (source.expectedId in loaded.installed) continue
                source.open().use {
                    staged += stage(it, loaded, compareUpdates = true, expectedId = source.expectedId)
                }
            }
            val additions = staged.map { it.pack }.filterNot { it.manifest.id in loaded.installed }
            return commit(additions) { copies ->
                publish(PackLibrary(loaded.packs + copies, loaded.disabled, loaded.previous, marketLayer = loaded.marketLayer),
                    markSeeded = true)
            }
        } finally {
            staged.forEach { it.close() }
        }
    }

    private fun loadInstalled(): PackLibrary {
        if (!folder.isDirectory && !folder.mkdirs()) throw PackError("无法打开资源包目录，请检查存储空间")
        val files = folder.listFiles() ?: throw PackError("无法读取资源包目录，请重试")
        val loaded = index.read(files.toList()) { PackArchive.read(it, verifyImage) }
        // 卸载只撤销索引引用；旧餐仍可能按需读图。下次冷启动才回收无引用的私有副本。
        val live = loaded.installed.values.mapTo(hashSetOf()) { it.file }
        live.addAll(loaded.previous.values)
        live.addAll(loaded.marketLayer.copies.map { it.pack.file })
        for (file in files) {
            val staged = file.extension == "part" && (file.name.startsWith("import-") || file.name.startsWith("index-"))
            // 部分读出时不能从可用包反推哪些文件已被卸载。
            if (staged || (loaded.damage == null && file.extension == "sypack" && file !in live)) file.delete()
        }
        return loaded
    }

    /** 只有能展示新旧对照的入口才可请求替换预览。旧的首次安装入口仍拒绝同 ID。 */
    fun preview(input: InputStream, compareUpdates: Boolean = false, checkActive: () -> Unit = {}) =
        preview(input, compareUpdates, expectedId = null, checkActive)

    fun preview(input: InputStream, compareUpdates: Boolean, expectedId: String?, checkActive: () -> Unit): PackReview {
        checkActive()
        return stage(input, open(), compareUpdates, expectedId, checkActive)
    }

    private fun stage(
        input: InputStream, current: PackLibrary, compareUpdates: Boolean, expectedId: String?,
        checkActive: () -> Unit = {},
    ): PackReview = stageArchive(input, checkActive) { pack ->
        if (expectedId != null && pack.manifest.id != expectedId)
            throw PackError("随附包 ID 不符，应为 $expectedId，实际为 ${pack.manifest.id}")
        if (!compareUpdates && pack.manifest.id in current.installed)
            throw PackError("已安装 " + pack.manifest.id + "，请在资源包设置中比较后替换")
        PackReview(pack, current)
    }

    private fun <T> stageArchive(
        input: InputStream, checkActive: () -> Unit = {}, prepare: (ResourcePack) -> T,
    ): T {
        checkActive()
        val temp = File.createTempFile("import-", ".part", folder)
        try {
            temp.outputStream().use { out ->
                val buffer = ByteArray(64 * 1024)
                var size = 0L
                while (true) {
                    checkActive()
                    val n = input.read(buffer)
                    checkActive()
                    if (n < 0) break
                    if (n == 0) throw PackError("无法读取资源包，请重新选择")
                    size += n
                    if (size > PackArchive.MAX_BYTES) throw PackError("资源包不能超过 128 MiB，请拆分后导入")
                    out.write(buffer, 0, n)
                }
                out.fd.sync()
            }
            checkActive()
            val pack = PackArchive.read(temp, verifyImage, checkActive)
            checkActive()
            return prepare(pack)
        } catch (error: Throwable) {
            temp.delete()
            throw error
        }
    }

    @Synchronized
    fun previewPrevious(base: PackLibrary, id: String, checkActive: () -> Unit = {}): PackReview {
        checkActive()
        checkCurrent(base)
        val file = base.previous[id] ?: throw PackError("找不到上一版，请重新选择资源包")
        val pack = PackArchive.read(file, verifyImage, checkActive)
        checkActive()
        if (pack.manifest.id != id) throw PackError("上一版的包 ID 不符，请重新选择资源包")
        return PackReview(pack, base)
    }

    @Synchronized
    fun install(review: PackReview, position: Int? = 0): PackLibrary {
        val pack = review.pack
        checkCurrent(review.base)
        require(pack.file.parentFile == folder && (review.rollback || pack.file.extension == "part"))
        // 替换和回退都会把原版变成上一版；不能拿损坏的副本覆盖已有备份。
        review.base.installed[pack.manifest.id]?.let(::validate)
        if (review.rollback) return publish(review.base.inserting(pack, position))
        return commit(listOf(pack)) { publish(review.base.inserting(it.single(), position)) }
    }

    private fun commit(staged: List<ResourcePack>, finish: (List<ResourcePack>) -> PackLibrary): PackLibrary {
        val copies = mutableListOf<ResourcePack>()
        try {
            for (pack in staged) {
                val target = File(folder, "pack-" + UUID.randomUUID() + ".sypack")
                Files.move(pack.file.toPath(), target.toPath(), StandardCopyOption.ATOMIC_MOVE)
                copies += pack.copy(file = target)
            }
            return finish(copies)
        } catch (failure: Throwable) {
            copies.forEach { it.file.delete() }
            throw failure
        }
    }

    @Synchronized
    fun commitMarket(base: PackLibrary, files: List<MarketFile>): PackLibrary {
        checkCurrent(base)
        return installMarket(base, files.map { file -> MarketInstall(file.source, file.item) { file.file.inputStream() } })
    }

    private fun installMarket(base: PackLibrary, incoming: List<MarketInstall>): PackLibrary {
        val batch = base.checkedBatch(incoming)
        val staged = mutableListOf<ResourcePack>()
        try {
            for (request in batch) {
                if (request.source.builtIn && request.source.subscriptionId != marketAssets?.official?.subscriptionId)
                    throw PackError("请先在市场确认更换官方目录")
                request.open().use { input ->
                    staged += stageArchive(input) { pack ->
                        pack.checkMarketDish(request.item)
                        pack
                    }
                }
            }
            return commit(staged) { copies ->
                val items = base.marketLayer.items.toMutableMap()
                for ((file, pack) in batch.zip(copies)) {
                    val old = items[file.item.id]
                    val copy = MarketCopy(pack, file.source.subscriptionId, file.source.name, file.item.sha256)
                    items[file.item.id] = MarketChange(copy, old?.current, old?.enabled ?: true)
                }
                publish(base.withMarket(MarketLayer(items)))
            }
        } finally {
            staged.forEach { it.file.delete() }
        }
    }

    @Synchronized
    fun editMarket(base: PackLibrary, foodId: String, change: MarketEdit): PackLibrary {
        checkCurrent(base)
        return publish(base.withMarket(base.marketLayer.edit(foodId, change)))
    }

    @Synchronized
    fun apply(base: PackLibrary, order: PackOrder): PackLibrary {
        checkCurrent(base)
        val next = base.arranged(order)
        // 旧副本损坏时推迟首次交付，直到用户明确移除；本次仍只有一个索引提交点。
        if (firstDelivery && next.damage == null) return seed(next)
        return publish(next)
    }

    private fun checkCurrent(base: PackLibrary) {
        if (open() !== base) throw PackError("资源包列表已变化，请重新打开后再试")
    }

    private fun validate(pack: ResourcePack) {
        val actual = try {
            PackArchive.read(pack.file, verifyImage)
        } catch (e: PackError) {
            throw PackError("${pack.manifest.id} 无法读取：${e.message?.removePrefix("ZIP：")}。请重开应用查看资源包")
        }
        if (actual != pack) throw PackError("${pack.manifest.id} 的文件已变化，请重新导入")
    }

    private fun publish(next: PackLibrary, markSeeded: Boolean = index.seeded): PackLibrary {
        if (next.damage != null) throw PackError("请先在资源包列表中移除无法读取的副本")
        // 冷启动会重新读取所有已装包，包括停用项。写索引前校验同一批副本。
        next.installed.values.forEach(::validate)
        next.marketLayer.copies.forEach { it.verify() }
        index.save(next, markSeeded, index.marketReady || marketAssets != null || next.market.isNotEmpty())
        published = next
        return next
    }
}
