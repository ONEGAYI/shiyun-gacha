package com.suian.shiyungacha

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.withContext

@Composable
internal fun PackSheet(
    page: PackPage, book: FamilyLobby, close: () -> Unit, pick: () -> Unit,
    install: (PackPage.Preview, Int?) -> Unit,
) {
    when (page) {
        is PackPage.Preview -> {
            val review = page.review
            if (review.comparison != null) {
                PackCompareSheet(book, review, close) { install(page, null) }
                return
            }
            val pack = review.pack
            var position by rememberSaveable(review) { mutableStateOf<Int?>(0) }
            val sample = remember(review, position) { review.base.inserting(pack, position ?: 0) }
            Sheet("导入预览", close, { SheetActions(close, "确认导入") { install(page, position) } }) {
                PackTitle(pack)
                PantryRule()
                val at = position
                Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Text(if (at == null) "暂不启用" else if (at == 0) "置顶启用" else "第 ${at + 1} 位",
                        Modifier.weight(1f), style = ink(16, Pantry.jade))
                    if (at != null) {
                        if (at > 0) PantryLink("上移", Pantry.jade) { position = at - 1 }
                        if (at < review.base.packs.size) PantryLink("下移", Pantry.jade) { position = at + 1 }
                        PantryLink("仅安装") { position = null }
                    } else PantryLink("启用") { position = 0 }
                }
                if (at == null) Hint("不改变当前菜品库。以下为置顶启用时的效果。")
                else if (at > 0) Hint("排在「" + review.base.packs[at - 1].manifest.name + "」之后")
                PackContents(sample, pack)
            }
        }
        is PackPage.Failure -> Sheet("未能导入", close, {
            SheetActions(close, "重新选文件", confirm = pick)
        }) { PantryError(page.reason) }
        is PackPage.Reading, PackPage.Installing, PackPage.Applying -> {
            val reading = page is PackPage.Reading
            val action = if (reading) "检查资源包" else if (page == PackPage.Applying) "应用更改" else "安装"
            PackProgress(action, if (reading) "取消读取" else null, close)
        }
        else -> Unit
    }
}

@Composable
internal fun PackProgress(action: String, cancel: String?, close: () -> Unit) {
    Dialog(close, properties = DialogProperties(dismissOnBackPress = cancel != null, dismissOnClickOutside = false)) {
        Column(Modifier.background(Pantry.paper, RoundedCornerShape(18.dp)).padding(22.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                CircularProgressIndicator(Modifier.size(24.dp), color = Pantry.jade, strokeWidth = 3.dp)
                Text("正在$action…", style = ink(17, Pantry.ink))
            }
            if (cancel != null) PantryLink(cancel, action = close)
        }
    }
}

@Composable
internal fun PackTitle(pack: ResourcePack) {
    val info = pack.manifest
    Text(info.name, Modifier.padding(top = 8.dp).semantics { heading() }, style = ink(21, Pantry.ink))
    Text(info.id + " · " + info.version, Modifier.padding(vertical = 3.dp), color = Pantry.seal, fontSize = 15.sp)
    Hint("作者：" + info.authors.joinToString("、"))
    info.description?.takeIf { it.isNotBlank() }?.let { Hint(it) }
}

@Composable
private fun Hint(text: String) {
    Text(text, Modifier.padding(bottom = 6.dp), color = Pantry.hint, fontSize = 15.sp, lineHeight = 21.sp)
}

// 预览按餐品计数。同一道菜的定义、贴图和题字只占一个位置，分栏不占位置。
internal fun packPreviewPaths(paths: List<String>): Set<String> =
    paths.asSequence().filter { foodIdAt(it) != null }.distinctBy(::foodIdAt).take(3).toSet()

/** 预览和已安装详情共用同一份来源判定，包括被覆盖的文件和暂缺的引用。 */
@Composable
internal fun PackContents(library: PackLibrary, pack: ResourcePack) {
    val active = pack.manifest.id in library.order.enabled
    val files = remember(library, pack) {
        pack.paths.filter { it.startsWith("assets/") }.sorted().map { library.trace(pack, it) }
    }
    val added = files.count {
        it.path.endsWith("/food.json") && foodIdAt(it.path) != null &&
            it.winner === pack && it.replaces.isEmpty()
    }
    val overrides = files.count { it.replaces.isNotEmpty() }
    PantryRule()
    Text(if (active) "新增 $added 道菜 · 覆盖 $overrides 个文件" else "已停用 · 未参与覆盖",
        Modifier.padding(vertical = 9.dp), style = ink(16, Pantry.jade))
    if (pack.labelFiles.isNotEmpty()) {
        Hint("含餐品标签。可在菜单的「管理标签」里选择用哪些标签筛选和搭配。")
    }
    for (dep in library.requirements(pack)) {
        val status = when {
            dep.current == null -> "缺少此包"
            !dep.enabled -> "已停用"
            !dep.met -> "当前 ${dep.current}，版本不足"
            else -> "已满足"
        }
        Text("依赖 ${dep.id} ≥ ${dep.minimum} · $status", Modifier.padding(bottom = 6.dp),
            color = if (dep.met) Pantry.hint else Pantry.seal, fontSize = 14.sp)
    }

    var limit by rememberSaveable(pack.manifest.id) { mutableIntStateOf(24) }
    val previews = remember(files) { packPreviewPaths(files.map { it.path }) }
    files.take(limit).forEach { file ->
        val food = foodIdAt(file.path)?.let { pack.foods[it] }
        PantryRule()
        Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
            val id = foodIdAt(file.path)
            if (active && id != null && file.path in previews) {
                key(library, id) {
                    val image by produceState<ImageBitmap?>(null) {
                        value = withContext(PackImage.previewWorker) {
                            PackImage.preview(library, id, 180)?.asImageBitmap()
                        }
                    }
                    image?.let {
                        Image(it, null, Modifier.padding(end = 10.dp).size(52.dp).clip(RoundedCornerShape(8.dp)))
                    }
                }
            }
            Column(Modifier.weight(1f)) {
                if (food != null && file.path.endsWith("/food.json")) {
                    Text(food.name, style = ink(17, Pantry.ink))
                    Text(food.id, color = Pantry.hint, fontSize = 14.sp)
                }
                when (val label = pack.labelFiles[file.path]) {
                    is PackFacet -> Text("分栏 · ${label.name}", style = ink(17, Pantry.ink))
                    is PackTag -> Text("标签 · ${label.name}", style = ink(17, Pantry.ink))
                    is PackBindings -> Text("关联 · ${label.links.values.sumOf { it.size }} 项", style = ink(17, Pantry.ink))
                    null -> Unit
                }
                Text(file.path, Modifier.padding(vertical = 3.dp), color = Pantry.ink, fontSize = 14.sp)
                val winner = file.winner?.manifest
                val status = when {
                    !active -> if (winner == null) "未启用" else "当前来自 " + winner.label
                    file.waiting != null -> "等待 · " + file.waiting +
                        (winner?.let { "；当前来自 " + it.label } ?: "")
                    file.winner !== pack && winner != null -> "被 " + winner.label + " 覆盖"
                    file.replaces.isNotEmpty() -> "覆盖 " + file.replaces.joinToString("、") { it.manifest.label }
                    food != null && file.path.endsWith("/food.json") -> "新增餐品"
                    file.path in pack.labelFiles -> "提供筛选"
                    else -> "提供素材"
                }
                Text(status, color = if (file.winner === pack) Pantry.jade else Pantry.seal, fontSize = 15.sp)
                if (file.winner === pack) library.labels.waiting(file.path)?.let { reason ->
                    Text(reason, color = Pantry.seal, fontSize = 15.sp)
                }
            }
        }
    }
    if (limit < files.size) PantryLink("继续查看 · 还剩 ${files.size - limit} 个文件") { limit += 24 }
}

internal val PackManifest.label get() = "$name（$id）"
