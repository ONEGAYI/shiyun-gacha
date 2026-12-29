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
import kotlinx.coroutines.*
import java.io.InputStream

internal sealed interface PackPage {
    data object ListPacks : PackPage
    data object Picking : PackPage
    class Reading(val job: Job) : PackPage
    class Preview(val review: PackReview) : PackPage
    data object Installing : PackPage
    data object Installed : PackPage
    class Failure(val reason: String) : PackPage
}

/** 选择文件、校验和确认属于同一次导入；转屏沿用预览，不把文件或 URI 写进菜单。 */
internal class PackTransferState : ViewModel() {
    var library by mutableStateOf<PackLibrary?>(null)
        private set
    var page by mutableStateOf<PackPage?>(null)
        private set
    var loadError by mutableStateOf<String?>(null)
        private set

    suspend fun load(store: PackStore) {
        if (library != null) return
        try {
            val loaded = withContext(Dispatchers.IO) { store.open() }
            if (library == null) library = loaded
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            loadError = (e as? PackError)?.message ?: "没能打开资源包，请检查存储空间后重试"
        }
    }

    fun show() {
        if (page == null) page = PackPage.ListPacks
    }

    fun pick(launch: () -> Unit) {
        if (page != PackPage.ListPacks && page !is PackPage.Failure) return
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
            is PackPage.Reading -> shown.job.cancel()
            is PackPage.Preview -> shown.review.close()
            PackPage.Installing -> return
            else -> Unit
        }
        page = if (shown == PackPage.ListPacks || shown == PackPage.Installed) null else PackPage.ListPacks
    }

    suspend fun preview(store: PackStore, input: () -> InputStream?) {
        if (page != PackPage.Picking) return
        val reading = PackPage.Reading(currentCoroutineContext().job)
        page = reading
        var staging: PackReview? = null
        try {
            withContext(Dispatchers.IO) {
                val stream = input() ?: throw PackError("没有读到文件，请选择本机的 .sypack 文件")
                stream.use { staging = store.preview(it) }
            }
            if (page === reading) {
                page = PackPage.Preview(checkNotNull(staging))
                staging = null
            }
        } catch (e: CancellationException) {
            if (page === reading) page = PackPage.ListPacks
            throw e
        } catch (e: Exception) {
            if (page === reading) page = PackPage.Failure((e as? PackError)?.message
                ?: "无法读取，请选择完整的本地资源包，并检查可用空间。")
        } finally {
            staging?.close()
        }
    }

    suspend fun confirm(store: PackStore, shown: PackPage.Preview) {
        if (page !== shown) return
        page = PackPage.Installing
        try {
            library = withContext(Dispatchers.IO) { store.install(shown.review) }
            loadError = null
            page = PackPage.Installed
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            page = PackPage.Failure((e as? PackError)?.message ?: "没能安装，请检查可用空间后重新导入。")
        } finally {
            shown.review.close()
        }
    }

    override fun onCleared() {
        (page as? PackPage.Preview)?.review?.close()
    }
}

@Composable
internal fun rememberPackTransfer(home: HomeControl, store: PackStore): PackTransferState {
    val activity = LocalActivity.current as ComponentActivity
    val resolver = activity.applicationContext.contentResolver
    val state = remember(activity) { ViewModelProvider(activity)[PackTransferState::class.java] }
    LaunchedEffect(state, store) { state.load(store) }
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
        PackPage.Installed -> LaunchedEffect(page) {
            state.dismiss(page)
            home.edit()
        }
        else -> PackSheet(page, state.library, state.loadError, { state.dismiss(page) }, pick) { shown ->
            state.viewModelScope.launch { state.confirm(store, shown) }
        }
    }
    return state
}
