package com.suian.shiyungacha

import android.content.ContentResolver
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.compose.runtime.*
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import kotlinx.coroutines.*
import java.io.InputStream

internal sealed interface PackPage {
    data object ListPacks : PackPage
    class Market(val session: MarketSession) : PackPage
    data object Picking : PackPage
    class Reading(val job: Job) : PackPage
    class Preview(val review: PackReview, val fromFamilyAssets: Boolean = false) : PackPage
    data object Installing : PackPage
    data object Applying : PackPage
    data object Installed : PackPage
    class Failure(val reason: String) : PackPage
}

private fun Exception.packMessage(fallback: String): String {
    val reason = (this as? PackError)?.message ?: return fallback
    return if (reason.startsWith("ZIP：ZIP ")) reason.removePrefix("ZIP：") else reason
}

/** 选择文件、校验和确认属于同一次导入；转屏沿用预览，不把文件或 URI 写进菜单。 */
internal class PackTransferState(private val marketHost: MarketHost? = null) : ViewModel() {
    var library by mutableStateOf<PackLibrary?>(null)
        private set
    var page by mutableStateOf<PackPage?>(null)
        private set
    var loadError by mutableStateOf<String?>(null)
        private set
    private var draft by mutableStateOf<PackOrder?>(null)
    val order get() = draft ?: library?.order
    val dirty get() = draft != null
    var applyError by mutableStateOf<String?>(null)
        private set
    var notice by mutableStateOf<String?>(null)
        private set
    var fromMenu = false
        private set
    val canOpenMarket get() = marketHost != null && library != null && library?.damage == null &&
        loadError == null && !dirty && (page == null || page == PackPage.ListPacks && !fromMenu)

    /** 资源包页、挑菜页、导入预览借用同一快照；关闭后回到原入口，不触发保存或导入。 */
    fun showMarket(missing: Set<String>? = null, scope: CoroutineScope = viewModelScope) {
        if (!canOpenMarket) return
        val base = library ?: return
        val requested = missing?.minus(base.foods.keys)
        if (requested?.isEmpty() == true) return
        val previous = page
        val session = MarketSession(scope, checkNotNull(marketHost), base, requested,
            publish = { library = it; notice = null; applyError = null },
            exit = { page = previous },
        )
        page = PackPage.Market(session)
        session.load()
    }

    suspend fun load(store: PackStore) {
        if (library != null && loadError == null) return
        val retry = loadError != null
        loadError = null
        val loaded = store.snapshot(retry)
        if (loaded === store.published) {
            library = loaded
            loadError = store.openFailure?.packMessage("没能打开资源包，请检查存储空间后重试")
        }
    }

    fun show(fromMenu: Boolean = false) {
        if (page != null) return
        this.fromMenu = fromMenu
        page = PackPage.ListPacks
    }

    fun arrange(next: PackOrder) {
        if (page != PackPage.ListPacks) return
        draft = next.takeIf { it != library?.order }
        notice = null
        applyError = null
    }

    suspend fun applyChanges(store: PackStore) {
        val base = library ?: return
        val next = draft ?: return
        if (page != PackPage.ListPacks) return
        page = PackPage.Applying
        try {
            library = withContext(Dispatchers.IO) { store.apply(base, next) }
            draft = null
            notice = if (fromMenu) null else "更改已生效"
            applyError = null
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            applyError = e.packMessage("无法应用更改，请检查可用空间后重试")
        } finally {
            // 补包生效后回到原菜单预览；失败保留调整草稿和重试入口。
            page = if (fromMenu && !dirty) null else PackPage.ListPacks
        }
    }

    fun pick(launch: () -> Unit) {
        if (dirty || (page != PackPage.ListPacks && page !is PackPage.Failure)) return
        notice = null
        page = PackPage.Picking
        try {
            launch()
        } catch (_: Exception) {
            page = PackPage.Failure("打不开系统文件选择器，请检查手机的文件管理功能。")
        }
    }

    fun cancelPick() {
        if (page == PackPage.Picking) page = PackPage.ListPacks
    }

    fun dismiss(shown: PackPage) {
        if (page !== shown) return
        when (shown) {
            is PackPage.Market -> return shown.session.close()
            is PackPage.Reading -> shown.job.cancel()
            is PackPage.Preview -> shown.review.close()
            PackPage.ListPacks -> {
                draft = null
                notice = null
                applyError = null
            }
            PackPage.Installing, PackPage.Applying -> return
            else -> Unit
        }
        page = if (shown == PackPage.ListPacks || shown == PackPage.Installed) null else PackPage.ListPacks
    }

    suspend fun preview(store: PackStore, input: () -> InputStream?) {
        if (page != PackPage.Picking) return
        previewArchive(store, input)
    }

    suspend fun previewBundled(store: PackStore, pack: BundledPack = BundledPack.BASE) {
        if (page != PackPage.ListPacks || dirty || loadError != null || library?.damage != null) return
        val source = store.bundles[pack] ?: return
        notice = null
        previewArchive(store, source.open, source.expectedId)
    }

    private suspend fun previewArchive(store: PackStore, input: () -> InputStream?, bundledId: String? = null) {
        read(fromFamilyAssets = bundledId != null) { stage ->
            val stream = input() ?: throw PackError("没有读到文件，请选择本机的 .sypack 文件")
            readWhileActive(stream) {
                stage(store.preview(it, compareUpdates = true, expectedId = bundledId) { ensureActive() })
            }
        }
    }

    suspend fun previewPrevious(store: PackStore, id: String) {
        val current = library ?: return
        if (page != PackPage.ListPacks || dirty) return
        read { stage -> stage(store.previewPrevious(current, id) { ensureActive() }) }
    }

    private suspend fun read(
        fromFamilyAssets: Boolean = false, prepare: CoroutineScope.((PackReview) -> Unit) -> Unit,
    ) {
        val reading = PackPage.Reading(currentCoroutineContext().job)
        page = reading
        var staging: PackReview? = null
        try {
            withContext(Dispatchers.IO) {
                ensureActive()
                prepare { staging = it }
            }
            if (page === reading) {
                page = PackPage.Preview(checkNotNull(staging), fromFamilyAssets)
                staging = null
            }
        } catch (e: CancellationException) {
            if (page === reading) page = PackPage.ListPacks
            throw e
        } catch (e: Exception) {
            if (page === reading) page = PackPage.Failure(e.packMessage("无法读取，请选择完整的本地资源包，并检查可用空间。"))
        } finally {
            staging?.close()
        }
    }

    suspend fun confirm(store: PackStore, shown: PackPage.Preview, position: Int? = 0) {
        if (page !== shown) return
        page = PackPage.Installing
        try {
            val installed = withContext(Dispatchers.IO) { store.install(shown.review, position) }
            library = installed
            loadError = null
            page = if (fromMenu && shown.review.pack.manifest.id in installed.order.enabled) {
                null
            } else if (shown.review.comparison != null) {
                notice = (if (shown.review.rollback) "已回退 · " else "已替换 · ") + shown.review.pack.manifest.name
                PackPage.ListPacks
            } else if (shown.fromFamilyAssets && position != null) {
                // 补齐主题包后留在列表，方便接着换基础包。
                notice = "已启用 · " + shown.review.pack.manifest.name
                PackPage.ListPacks
            } else if (position == null || shown.review.pack.foods.isEmpty()) {
                notice = if (position == null) "已安装，暂未启用" else "资源包已启用"
                PackPage.ListPacks
            } else PackPage.Installed
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            page = PackPage.Failure(e.packMessage("没能安装，请检查可用空间后重新导入。"))
        } finally {
            shown.review.close()
        }
    }

    override fun onCleared() {
        (page as? PackPage.Market)?.session?.close()
        (page as? PackPage.Preview)?.review?.close()
    }
}

@Composable
internal fun rememberPackTransfer(
    home: HomeControl, store: PackStore, adjust: (MealMenu) -> Unit,
): PackTransferState {
    val activity = LocalActivity.current as ComponentActivity
    val resolver = activity.applicationContext.contentResolver
    val state = remember(activity) {
        val host = activity.application as? MarketHost
        val factory = viewModelFactory { initializer { PackTransferState(host) } }
        ViewModelProvider(activity, factory)[PackTransferState::class.java]
    }
    LaunchedEffect(state, store) { if (state.loadError == null) state.load(store) }
    LaunchedEffect(state.loadError) {
        if (state.loadError != null) home.notice = HomeNotice("菜品库未完整载入，可在「设置 → 资源包」重新读取")
    }
    val library = state.library
    LaunchedEffect(home, library, home.book.menus) {
        if (library != null) home.followPacks(library)
    }
    LaunchedEffect(library?.damage) {
        if (library?.damage != null) home.notice = HomeNotice("有资源包无法读取，可在「设置 → 资源包」中处理")
    }
    val picker = rememberLauncherForActivityResult(remember { OpenDocument() }) { uri ->
        if (uri == null) state.cancelPick()
        else state.viewModelScope.launch {
            state.preview(store) {
                if (uri.scheme != ContentResolver.SCHEME_CONTENT) throw PackError("请使用系统文件选择器打开本机资源包")
                resolver.openInputStream(uri)
            }
        }
    }
    // 文件管理器可能只认识 ZIP 或标为普通二进制，始终按内容判定。
    val pick = { state.pick { picker.launch(arrayOf("*/*")) } }
    when (val page = state.page) {
        null, PackPage.Picking -> Unit
        is PackPage.Market -> MarketEntry(page.session, resolver)
        PackPage.Installed -> LaunchedEffect(page) {
            state.dismiss(page)
            home.edit()
            if (library != null && home.book.hasDishUpdates(library))
                home.notice = HomeNotice("有菜品可更新，点菜单里的「更新」查看")
        }
        PackPage.ListPacks -> PackManager(state, home, { state.dismiss(page) }, pick,
            reload = { state.viewModelScope.launch { state.load(store) } },
            bundles = store.bundles.keys,
            importBundle = { pack -> state.viewModelScope.launch { state.previewBundled(store, pack) } },
            apply = { state.viewModelScope.launch { state.applyChanges(store) } },
            previous = { id -> state.viewModelScope.launch { state.previewPrevious(store, id) } },
            adjust = { menu -> state.dismiss(page); adjust(menu) },
        )
        else -> PackSheet(page, home.book, { state.dismiss(page) }, pick) { shown, position ->
            state.viewModelScope.launch { state.confirm(store, shown, position) }
        }
    }
    return state
}
