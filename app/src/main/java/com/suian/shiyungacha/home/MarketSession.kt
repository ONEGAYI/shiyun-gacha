package com.suian.shiyungacha

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.*
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import java.io.InputStream

/** 家庭版进程内共用一份只读菜品库快照和一个目录仓库。 */
internal interface MarketHost {
    val packs: PackStore
    val marketFeed: MarketFeed
}

/** 一次进入、一次返回。由 PackTransferState 持有，不保存 Activity、启动器或菜单文件。 */
internal class MarketSession(
    private val scope: CoroutineScope,
    private val host: MarketHost,
    private var library: PackLibrary,
    private val requested: Set<String>?,
    private val publish: (PackLibrary) -> Unit,
    private val exit: () -> Unit,
) : MarketActions {
    var view by mutableStateOf(MarketView(installed = library.market, missing = requested.orEmpty()))
        private set
    private val pictures = Semaphore(3)
    private var running: Job? = null
    private var leaving = false
    var needsPicker by mutableStateOf(false)
        private set
    private var awaitingZip = false

    private fun work(label: String, cancellable: Boolean = false, action: suspend () -> Unit) {
        if (leaving || view.busy != null) return
        view = view.copy(busy = label, cancellable = cancellable, message = null, error = null)
        running = scope.launch(start = CoroutineStart.UNDISPATCHED) {
            try {
                action()
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                val reason = (e as? PackError)?.message ?: "操作未完成，请检查网络和本机空间后重试。"
                view = view.copy(error = reason)
            } finally {
                view = view.copy(busy = null, cancellable = false)
                if (leaving) exit()
            }
        }
    }

    override fun close() {
        if (leaving) return
        when {
            view.cancellable -> {
                leaving = true
                view = view.copy(busy = "正在取消…", cancellable = false)
                running?.cancel()
            }
            view.busy != null -> return
            view.candidate != null -> discard(closing = true)
            else -> { leaving = true; exit() }
        }
    }

    fun load() = work("正在读取本机目录…", cancellable = true) {
        val sources = withContext(Dispatchers.IO) { host.marketFeed.sources() }
        view = view.copy(sources = sources)
    }

    private fun inspectSource(label: String, read: CoroutineScope.(MarketFeed) -> MarketSource) {
        if (view.candidate != null) return
        work(label, cancellable = true) {
            try {
                val (candidate, previous) = withContext(Dispatchers.IO) {
                    val feed = host.marketFeed
                    val candidate = runInterruptible { read(feed) }
                    candidate to feed.previous(candidate)
                }
                view = view.copy(candidate = candidate, replacing = previous)
            } catch (e: Exception) {
                withContext(NonCancellable + Dispatchers.IO) { host.marketFeed.discardCandidate() }
                throw e
            }
        }
    }

    override fun inspect(address: String) = inspectSource("正在查看来源…") { it.inspect(address) }

    override fun pickZip() {
        if (leaving || view.busy != null || view.candidate != null) return
        view = view.copy(busy = "正在选择离线目录 ZIP…", error = null, message = null)
        needsPicker = true
    }

    /** 转屏后只接收结果，不用重建的启动器再次发起选择。 */
    fun launchPicker(launch: () -> Unit) {
        if (!needsPicker) return
        needsPicker = false
        awaitingZip = true
        try {
            launch()
        } catch (_: Exception) {
            awaitingZip = false
            view = view.copy(busy = null, error = "打不开系统文件选择器，请检查手机的文件管理功能。")
        }
    }

    fun pickedZip(open: (() -> InputStream?)?) {
        if (!awaitingZip) return
        awaitingZip = false
        view = view.copy(busy = null)
        if (open == null) return
        inspectSource("正在核对离线目录…") { feed ->
            val input = open() ?: throw PackError("无法打开文件，请重新选择本机的离线目录 ZIP。")
            readWhileActive(input, feed::inspectZip)
        }
    }

    override suspend fun preview(source: MarketSource, item: MarketItem): ByteArray? = pictures.withPermit {
        fun active() = !leaving && (source == view.candidate || source in view.sources)
        if (!active()) return@withPermit null
        runInterruptible(Dispatchers.IO) { host.marketFeed.preview(source, item) }.takeIf { active() }
    }

    override fun subscribe() {
        val candidate = view.candidate ?: return
        work("正在保存来源…") {
            val sources = withContext(Dispatchers.IO) { host.marketFeed.subscribe(candidate) }
            view = view.copy(sources = sources, candidate = null, replacing = null,
                message = if (candidate.offline) "已使用离线目录 · " + candidate.name else "已订阅 · " + candidate.name)
        }
    }

    override fun discardCandidate() = discard(closing = false)

    private fun discard(closing: Boolean) {
        if (view.candidate == null) return
        work("正在关闭预览…") {
            withContext(NonCancellable + Dispatchers.IO) { host.marketFeed.discardCandidate() }
            view = view.copy(candidate = null, replacing = null)
            leaving = closing
        }
    }

    override fun unsubscribe(source: MarketSource) {
        if (view.candidate != null || source !in view.sources || source.builtIn) return
        work("正在取消订阅…") {
            val sources = withContext(Dispatchers.IO) { host.marketFeed.unsubscribe(source) }
            view = view.copy(sources = sources, message = "已取消订阅，已安装的餐品仍可使用")
        }
    }

    override fun refresh(source: MarketSource) {
        if (view.candidate != null || source !in view.sources) return
        work("正在检查目录…", cancellable = true) {
            val sources = runInterruptible(Dispatchers.IO) { host.marketFeed.refresh(source) }
            view = view.copy(sources = sources, message = "已检查 · " + source.name)
        }
    }

    override fun install(items: List<MarketItem>) {
        if (items.isEmpty() || view.candidate != null) return
        work("正在核对餐品…", cancellable = true) {
            // 用户确认后再按当前快照核对整批。即使最后一项失效也不先下载前面的菜。
            val tab = if (requested == null) MarketTab.BROWSE else MarketTab.MISSING
            val rows = MarketPicker(view).shown(tab).associateBy { it.id }
            val batch = items.map { item ->
                val row = rows[item.id]
                if (row?.offer != item || row.source == null) throw PackError("餐品列表已变化，请重新选择。")
                row.source to item
            }.distinctBy { it.second.id }
            val staged = mutableListOf<MarketFile>()
            try {
                for ((index, pair) in batch.withIndex()) {
                    val (source, item) = pair
                    val action = if (source.local(item)) "读取" else "下载"
                    view = view.copy(busy = "$action ${index + 1}/${batch.size} · ${item.name}")
                    // 取消有可能发生在切回主线程时，先在 IO 线程接管文件，保证 finally 能找到它。
                    runInterruptible(Dispatchers.IO) { staged += host.marketFeed.download(source, item) }
                }
                val updated = batch.count { it.second.id in library.market }
                val added = batch.size - updated
                val summary = buildList {
                    if (added > 0) add("安装 $added 道")
                    if (updated > 0) add("更新 $updated 道")
                }.joinToString("、")
                view = view.copy(busy = "正在${summary}餐品…", cancellable = false)
                val installed = withContext(Dispatchers.IO) { host.packs.commitMarket(library, staged) }
                accept(installed, "已${summary}餐品")
            } finally {
                withContext(NonCancellable + Dispatchers.IO) { staged.forEach { it.file.delete() } }
            }
        }
    }

    override fun edit(id: String, change: MarketEdit) {
        val item = view.installed[id] ?: return
        if (view.candidate != null) return
        if (requested != null && (change != MarketEdit.ENABLE || id !in view.missing)) return
        val verb = when (change) {
            MarketEdit.ENABLE -> "启用"
            MarketEdit.DISABLE -> "停用"
            MarketEdit.REMOVE -> "移除"
            MarketEdit.ROLLBACK -> "回退"
        }
        work("正在$verb · ${item.name}") {
            val next = withContext(Dispatchers.IO) { host.packs.editMarket(library, id, change) }
            accept(next, "已$verb · ${item.name}")
        }
    }

    private fun accept(next: PackLibrary, message: String) {
        library = next
        publish(next)
        val missing = requested.orEmpty() - next.foods.keys
        val result = when {
            requested == null -> message
            missing.isEmpty() -> "已补齐，可返回菜单"
            else -> "$message，还缺 ${missing.size} 道"
        }
        view = view.copy(installed = next.market, missing = missing, message = result)
    }
}
