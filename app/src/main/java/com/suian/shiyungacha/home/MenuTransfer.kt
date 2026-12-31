package com.suian.shiyungacha

import android.graphics.BitmapFactory
import android.net.Uri
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts.CreateDocument
import androidx.activity.result.contract.ActivityResultContracts.OpenDocument
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.*

private val unsafeFileChars = Regex("""[\\/:*?"<>|\p{Cc}\u2028-\u202E\u2066-\u2069]""")

private fun MealMenu.fileName(): String {
    val title = name.take(64).dropLastWhile { it.isHighSurrogate() }
        .replace(unsafeFileChars, "_").trim { it.isWhitespace() || it == '.' }
    return "食运-${title.ifEmpty { meal.title + "菜单" }}.zip"
}

internal val MealMenu.exportSummary: String
    get() {
        if (dishes.isEmpty()) return "还没选菜，也可以导出分类和常用搭配。"
        val photos = sharedPhotoNames.size
        val variants = dishes.sumOf { it.variants.size }
        return buildList {
            add("导出 ${dishes.size} 道菜")
            if (variants > 0) add("$variants 种规格")
            add("${presets.size} 套搭配")
            if (photos > 0) add("含 $photos 张照片")
        }.joinToString(" · ")
    }

internal class MenuTransfer(val export: (MealMenu) -> Unit, val importMenu: () -> Unit)

internal sealed interface TransferPage {
    class PriceChoice(val source: MealMenu) : TransferPage {
        var includePrices by mutableStateOf(false)
    }
    class Picking(val source: MealMenu?) : TransferPage
    class Busy(val label: String, val reading: Job? = null) : TransferPage
    class Failure(val message: String, val source: MealMenu?) : TransferPage
    data class Preview(
        val originalName: String, val parcel: MenuParcel, val error: String? = null, val renamedDishes: Int = 0,
    ) : TransferPage
}

/** 只在本次活动的内存中保留导出快照或预览，转屏复用；照片和菜单不放入系统恢复包。 */
internal class MenuTransferState : ViewModel() {
    var page by mutableStateOf<TransferPage?>(null)
        private set

    fun pick(source: MealMenu?, launch: (String?) -> Unit) {
        if (page != null) return
        if (source != null && source.hasSharedPrices) page = TransferPage.PriceChoice(source)
        else launchPicker(source, launch)
    }

    fun continueExport(choice: TransferPage.PriceChoice, launch: (String?) -> Unit) {
        if (page !== choice) return
        // 在离开应用前冻结要分享的内容。文件管理器返回、重试时都不再读原菜单或开关。
        val snapshot = if (choice.includePrices) choice.source else choice.source.withoutPrices()
        launchPicker(snapshot, launch)
    }

    private fun launchPicker(source: MealMenu?, launch: (String?) -> Unit) {
        page = TransferPage.Picking(source)
        try {
            launch(source?.fileName())
        } catch (e: CancellationException) {
            cancelPick()
            throw e
        } catch (_: Exception) {
            page = TransferPage.Failure("打不开系统文件选择器，请检查手机的文件管理功能。", source)
        }
    }

    fun retry(failure: TransferPage.Failure, launch: (String?) -> Unit) {
        if (page !== failure) return
        launchPicker(failure.source, launch)
    }

    fun cancelPick() {
        if (page is TransferPage.Picking) page = null
    }

    fun dismiss(shown: TransferPage) {
        if (page !== shown) return
        if (shown is TransferPage.Busy && shown.reading == null) return
        page = null
        if (shown is TransferPage.Busy) shown.reading?.cancel()
    }

    private suspend fun work(
        task: TransferPage.Busy, fallback: String, failed: (String) -> TransferPage?, action: suspend () -> TransferPage?,
    ) {
        page = task
        val next = try {
            action()
        } catch (e: CancellationException) {
            if (page === task) page = failed("操作已中断，请重试。")
            throw e
        } catch (e: Exception) {
            failed((e as? MenuFileError)?.message ?: fallback)
        }
        // 取消读取后文件提供方可能才返回，此时不能挤掉后续的新操作。
        if (page === task) page = next
    }

    suspend fun export(write: suspend (MealMenu) -> Unit): Boolean {
        val source = (page as? TransferPage.Picking)?.source ?: return false
        work(TransferPage.Busy("正在导出菜单…"), "写入失败，请检查可用空间或换个保存位置。",
            { TransferPage.Failure(it, source) }) {
            write(source)
            null
        }
        return page == null
    }

    suspend fun preview(prepare: (MealMenu) -> MealMenu, load: suspend () -> MenuParcel) {
        val picking = page as? TransferPage.Picking ?: return
        if (picking.source != null) return
        val read = TransferPage.Busy("正在读取菜单…", currentCoroutineContext().job)
        work(read, "无法读取，请选用食运导出的 ZIP 文件。", { TransferPage.Failure(it, null) }) {
            val raw = load()
            currentCoroutineContext().ensureActive()
            // 旧文件允许同名菜。预览即采用最终编号，按实际菜名核对题字，照片仍跟原行走。
            val menu = prepare(raw.menu).uniqueDishNames()
            val renamed = raw.menu.dishes.zip(menu.dishes).count { (before, after) -> before.name != after.name }
            TransferPage.Preview(raw.menu.name, raw.copy(menu = menu), renamedDishes = renamed)
        }
    }

    suspend fun confirm(
        review: TransferPage.Preview, commit: (MealMenu) -> Boolean,
        install: suspend (MenuParcel, (MealMenu) -> Boolean) -> Boolean,
    ) {
        if (page !== review) return
        val failure = "没能保存新菜单，请检查可用空间后重试。"
        // 落盘成功后，协程仍可能在切回主线程时被取消。此时绝不能再给出重试入口。
        var committed = false
        fun retry(message: String) = if (committed) null else review.copy(error = message)
        work(TransferPage.Busy("正在导入菜单…"), failure, ::retry) {
            val done = install(review.parcel) { menu -> commit(menu).also { committed = it } }
            if (done) null else retry(failure)
        }
    }
}

/** 选择器常驻首页，不依附可能已关闭的抽屉，也不从返回时正在编辑的菜单重新取值。 */
@Composable
internal fun rememberMenuTransfer(
    packs: PackTransferState?, prepare: (MealMenu) -> MealMenu, commit: (MealMenu) -> Boolean,
): MenuTransfer {
    val activity = LocalActivity.current as ComponentActivity
    val context = activity.applicationContext
    val state = remember(activity) { ViewModelProvider(activity)[MenuTransferState::class.java] }
    val library = packs?.library ?: LocalPackLibrary.current
    val scope = rememberCoroutineScope()
    fun picked(uri: Uri?, use: (Uri) -> Unit) {
        when {
            uri == null -> state.cancelPick()
            state.page is TransferPage.Picking -> use(uri)
            state.page == null -> Toast.makeText(context, "文件操作已中断，请从原菜单重试。", Toast.LENGTH_LONG).show()
        }
    }
    val save = rememberLauncherForActivityResult(remember { CreateDocument("application/zip") }) { result ->
        picked(result) { uri ->
            state.viewModelScope.launch {
                val saved = state.export { snapshot ->
                    MenuFiles.export(context, uri, snapshot, library, includePrices = snapshot.hasSharedPrices)
                }
                if (saved) Toast.makeText(context, "菜单已导出", Toast.LENGTH_SHORT).show()
            }
        }
    }
    val open = rememberLauncherForActivityResult(remember { OpenDocument() }) { result ->
        picked(result) { uri ->
            scope.launch(start = CoroutineStart.UNDISPATCHED) {
                state.preview(prepare) { MenuFiles.preview(context, uri) }
            }
        }
    }
    val launch: (String?) -> Unit = remember(open, save) {
        { name ->
            // 有的文件管理器把 ZIP 标成普通二进制文件，以实际读取的内容为准。
            if (name == null) open.launch(arrayOf("*/*")) else save.launch(name)
        }
    }
    when (val page = state.page) {
        is TransferPage.PriceChoice -> {
            val close = { state.dismiss(page) }
            Sheet("导出菜单", close, {
                TransferButtons(close, "选择保存位置") { state.continueExport(page, launch) }
            }) {
                Text(page.source.name, style = ink(20, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text(page.source.exportSummary, Modifier.padding(vertical = 8.dp), color = Pantry.hint, fontSize = 15.sp)
                PantryRule()
                SettingToggle("附带价格", page.includePrices, "包括单品统一价和规格价，不含实付和食记。") {
                    page.includePrices = it
                }
                if (page.source.presets.any { it.budgetFen != null }) {
                    SettingNote("常用搭配的预算会保留。不附带价格时，家人可以先不限预算抽，或补价后按预算抽。")
                }
            }
        }
        is TransferPage.Busy -> TransferProgress(page) { state.dismiss(page) }
        is TransferPage.Failure -> {
            val close = { state.dismiss(page) }
            val writing = page.source != null
            Sheet(if (writing) "导出未完成" else "导入未完成", close, {
                TransferButtons(close, if (writing) "重新保存" else "重新选文件") { state.retry(page, launch) }
            }) { PantryError(page.message) }
        }
        // 补包借用设置里的管理器；保留这份预览和附件，但不在文件选择器或资源包面板上叠第二张弹窗。
        is TransferPage.Preview -> if (packs?.page == null) ImportPreview(page, packs, { state.dismiss(page) }) {
            // 提交使用当前首页的回调；旧首页销毁时取消未提交的安装，保留预览供重试。
            scope.launch(start = CoroutineStart.UNDISPATCHED) {
                state.confirm(page, commit) { parcel, saveMenu -> MenuFiles.install(context, parcel, saveMenu) }
            }
        }
        is TransferPage.Picking, null -> Unit
    }
    return remember(state, launch) { MenuTransfer({ state.pick(it, launch) }, { state.pick(null, launch) }) }
}

@Composable
private fun TransferProgress(task: TransferPage.Busy, close: () -> Unit) {
    val canCancel = task.reading != null
    Dialog(close, properties = DialogProperties(dismissOnBackPress = canCancel, dismissOnClickOutside = false)) {
        Column(Modifier.background(Pantry.paper, RoundedCornerShape(18.dp)).padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                CircularProgressIndicator(Modifier.size(24.dp), color = Pantry.jade, strokeWidth = 3.dp)
                Text(task.label, style = ink(17, Pantry.ink))
            }
            if (canCancel) PantryLink("取消读取", action = close)
        }
    }
}

@Composable
private fun TransferButtons(close: () -> Unit, label: String, confirm: () -> Unit) {
    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        PantryButton("取消", Modifier.weight(1f), action = close)
        PantryButton(label, Modifier.weight(1.65f), primary = true, action = confirm)
    }
}

@Composable
private fun ImportPreview(
    review: TransferPage.Preview, packs: PackTransferState?, close: () -> Unit, confirm: () -> Unit,
) {
    val menu = review.parcel.menu
    val photos = review.parcel.photos
    Sheet("导入预览", close, {
        TransferButtons(close, if (review.error == null) "确认导入" else "重试导入", confirm)
    }) {
        review.error?.let { PantryError(it) }
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(menu.meal.title, Modifier.background(Pantry.jade, RoundedCornerShape(6.dp)).padding(8.dp, 4.dp),
                style = ink(15, Pantry.gilt))
            // 保留末尾的重名编号。
            Text(menu.name, Modifier.weight(1f), style = ink(22, Pantry.ink),
                maxLines = 1, overflow = TextOverflow.MiddleEllipsis)
        }
        if (menu.name != review.originalName) {
            Text("已有同名菜单，文件原名为「${review.originalName}」。", Modifier.padding(top = 6.dp),
                color = Pantry.seal, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
        Text("将新增一套菜单，原菜单和草稿都会保留。", Modifier.padding(vertical = 10.dp),
            color = Pantry.hint, fontSize = 15.sp)
        if (packs != null) MenuPackStatus(menu, packs)
        PantryRule()
        val dishes = menu.dishes.joinToString("、", limit = 8, truncated = "…") { it.name }
        PreviewPart("${menu.dishes.size} 道菜 · ${photos.size} 张照片签面", dishes.ifEmpty { "导入后可以继续添菜。" })
        if (review.renamedDishes > 0) {
            Text("已为 ${review.renamedDishes} 道同名菜加上编号。", Modifier.padding(top = 4.dp),
                color = Pantry.seal, fontSize = 15.sp)
        }
        if (photos.isNotEmpty()) {
            Row(Modifier.padding(top = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                menu.sharedPhotos.entries.take(3).forEach { (key, name) ->
                    photos[key]?.let { PhotoSample(it, name) }
                }
            }
        }
        VariantPreview(menu)
        PreviewPart("${menu.categories.size} 个分类",
            menu.categories.joinToString("、", limit = 8, truncated = "…") { it.name })
        val groups = menu.facets.filterNot { it.id == PickerAxis.GROUP.id }
        if (groups.isNotEmpty()) {
            PreviewPart("${groups.size} 个标签组 · ${groups.sumOf { it.tags.size }} 个标签",
                groups.joinToString("、", limit = 8, truncated = "…") {
                    if (it.enabled) it.name else "${it.name}（未启用）"
                })
        }
        PreviewPart("${menu.presets.size} 套常用搭配",
            menu.presets.joinToString("、", limit = 5, truncated = "…", transform = menu::sharedPlanLabel))
        Text("默认：${menu.selected ?: "任选一份"}", Modifier.padding(vertical = 6.dp), color = Pantry.hint,
            fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun VariantPreview(menu: MealMenu) {
    val variants = menu.dishes.sumOf { it.variants.size }
    val budget = menu.presets.any { it.budgetFen != null }
    if (variants == 0 && !budget && !menu.hasSharedPrices) return
    val missing = menu.dishes.any { dish ->
        dish.priceFen == null && (dish.variants.isEmpty() || dish.variants.any { it.priceFen == null })
    }
    val prices = when {
        !menu.hasSharedPrices -> "未附价格"
        missing -> "部分未标价"
        else -> "含价格"
    }
    val sample = remember(menu) {
        menu.dishes.asSequence().filter { it.variants.isNotEmpty() || it.priceFen != null }
            .flatMap { menu.optionsFor(it).asSequence() }.joinToString("、", limit = 4, truncated = "…") { choice ->
                buildString {
                    append(choice.dish.name)
                    choice.label?.let { append(" $it") }
                    if (choice.variant != null && choice.variant.id == choice.dish.defaultVariantId) append("（默认）")
                    choice.priceFen?.let { append(if (it == 0L) " 免费" else " ${formatFen(it)}") }
                }
            }
    }
    PreviewPart(if (variants == 0) prices else "$variants 种规格 · $prices", sample)
    if (budget && missing) SettingNote("预算已保留。未标价的菜可以先不限预算抽，或补价后按预算抽。")
}

@Composable
private fun PreviewPart(title: String, detail: String) {
    Text(title, Modifier.padding(top = 12.dp).semantics { heading() }, style = ink(16, Pantry.jade))
    if (detail.isNotEmpty()) Text(detail, Modifier.padding(top = 4.dp), color = Pantry.ink,
        fontSize = 16.sp, lineHeight = 23.sp, maxLines = 3, overflow = TextOverflow.Ellipsis)
}

@Composable
private fun PhotoSample(bytes: ByteArray, name: String) {
    val photo by produceState<ImageBitmap?>(null, bytes) {
        value = withContext(Dispatchers.Default) {
            // 仅预览前三张已验证的签面，最长边不超过 640 像素；小图不再降采样。
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size)?.asImageBitmap()
        }
    }
    val tile = Modifier.size(72.dp, 54.dp).clip(RoundedCornerShape(8.dp))
    val image = photo
    if (image == null) Spacer(tile.background(Pantry.soft))
    else Image(image, "$name 的照片签面", tile, contentScale = ContentScale.Crop)
}
