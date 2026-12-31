package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun FoodMarket(view: MarketView, actions: MarketActions) {
    // 补齐到最后一道后也留在原入口，避免把普通市场的餐品误当成菜单缺项。
    val missingOnly = rememberSaveable { view.missing.isNotEmpty() }
    val picker = remember(view.sources, view.installed, view.missing) { MarketPicker(view) }
    var managing by rememberSaveable { mutableStateOf(false) }
    var selecting by remember(picker) { mutableStateOf(false) }
    fun back() {
        when {
            view.busy != null -> if (view.cancellable) actions.close()
            view.candidate != null -> actions.discardCandidate()
            managing -> managing = false
            selecting -> selecting = false
            else -> actions.close()
        }
    }
    val title = when {
        managing -> "餐品来源"
        selecting -> "选择餐品"
        missingOnly -> "补齐餐品"
        else -> "餐品市场"
    }
    Dialog(::back, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        val state = rememberSaveableStateHolder()
        val typing = WindowInsets.isImeVisible
        BoxWithConstraints(Modifier.fillMaxSize().background(Pantry.jade).safeDrawingPadding().imePadding()
            .background(Pantry.paper).semantics { paneTitle = title }, contentAlignment = Alignment.TopCenter) {
            val showTitle = !typing || maxHeight >= 320.dp
            Column(Modifier.widthIn(max = 600.dp).fillMaxSize()) {
                if (showTitle)
                    MarketRoof(title, ::back, !managing && !selecting) { managing = true }
                MarketNotice(view)
                if (managing) {
                    MarketManage(view.sources, actions)
                } else state.SaveableStateProvider("browse") {
                    MarketBrowser(picker, actions, missingOnly, typing, selecting,
                        select = { selecting = it }, manage = { managing = true })
                }
            }
        }
        view.candidate?.let { source ->
            MarketCandidate(source, view.sources.find { it.namespace == source.namespace }, actions, view.error)
        }
        view.busy?.let { progress ->
            PackProgress(progress.removePrefix("正在").removeSuffix("…"),
                if (view.cancellable) "取消" else null, actions::close)
        }
    }
}

@Composable
private fun MarketRoof(title: String, back: () -> Unit, showSources: Boolean, manage: () -> Unit) {
    Box(Modifier.fillMaxWidth().background(Pantry.jade)) {
        Image(painterResource(R.drawable.pantry_river), null, Modifier.matchParentSize(),
            contentScale = ContentScale.FillBounds, alpha = .72f)
        Box(Modifier.matchParentSize().background(Brush.horizontalGradient(
            .12f to Pantry.jade.copy(.94f), .54f to Pantry.jade.copy(.72f), .81f to Pantry.jade.copy(.20f),
            1f to Pantry.jade.copy(.75f))))
        Row(Modifier.fillMaxWidth().heightIn(min = 60.dp).padding(horizontal = 10.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = back),
                verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.rotate(90f)) { Mark(Symbol.Down, Pantry.gilt, 18.dp) }
                Text("返回", color = Pantry.gilt, fontSize = 15.sp)
            }
            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically) {
                Text(title, Modifier.weight(1f, fill = false).semantics { heading() }, style = ink(22, Pantry.gilt),
                    letterSpacing = 2.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text("食\n运", Modifier.padding(start = 5.dp).background(Pantry.red, RoundedCornerShape(3.dp))
                    .padding(3.dp, 2.dp).clearAndSetSemantics {}, style = ink(10, Pantry.gilt), lineHeight = 11.sp)
            }
            if (showSources) Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = manage),
                contentAlignment = Alignment.Center) {
                Text("来源", Modifier.background(Pantry.gilt, CircleShape).padding(horizontal = 13.dp, vertical = 6.dp),
                    style = ink(15, Pantry.jade))
            } else Spacer(Modifier.width(54.dp))
        }
    }
}

@Composable
private fun MarketNotice(view: MarketView) {
    val message = view.error ?: view.message
    var visible by remember(message, view.busy) { mutableStateOf(true) }
    if (!visible || message == null || view.busy != null) return
    val failed = view.error != null
    val color = if (failed) Pantry.seal else Pantry.jade
    Row(Modifier.fillMaxWidth().background(if (failed) Pantry.wash else Pantry.soft),
        verticalAlignment = Alignment.CenterVertically) {
        Text(message, Modifier.weight(1f).heightIn(max = 96.dp).verticalScroll(rememberScrollState())
            .semantics { liveRegion = LiveRegionMode.Polite }.padding(start = 14.dp, top = 8.dp, bottom = 8.dp),
            color = color, fontSize = 15.sp, lineHeight = 21.sp)
        Box(Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button) { visible = false }
            .semantics { contentDescription = "关闭提示" }, contentAlignment = Alignment.Center) {
            Mark(Symbol.Close, color, 19.dp)
        }
    }
}
