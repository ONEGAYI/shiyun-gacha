package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun ColumnScope.MarketManage(sources: List<MarketSource>, actions: MarketActions) {
    val focus = LocalFocusManager.current
    var address by rememberSaveable { mutableStateOf("") }
    var removing by remember(sources) { mutableStateOf<MarketSource?>(null) }
    Column(Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()).padding(16.dp)) {
        Text("从手机添加", Modifier.semantics { heading() }, style = ink(18, Pantry.jade))
        SettingNote("打不开网页时，请家人转发离线目录 ZIP。不用解压，确认后可断网选装。", Modifier.padding(vertical = 8.dp))
        PantryButton("导入离线目录 ZIP", Modifier.fillMaxWidth()) {
            focus.clearFocus()
            actions.pickZip()
        }
        Text("从网址添加", Modifier.padding(top = 20.dp).semantics { heading() }, style = ink(18, Pantry.jade))
        SettingNote("粘贴 GitHub 仓库或 HTTPS 目录地址，先看预览再订阅。", Modifier.padding(vertical = 8.dp))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically) {
            BasicTextField(address, { address = it }, singleLine = true,
                modifier = Modifier.weight(1f).heightIn(min = 48.dp)
                    .border(1.dp, Pantry.edge, RoundedCornerShape(12.dp)).padding(horizontal = 12.dp)
                    .semantics { contentDescription = "餐品来源地址" },
                textStyle = TextStyle(color = Pantry.ink, fontSize = 16.sp),
                cursorBrush = SolidColor(Pantry.jade),
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri, imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                decorationBox = { field ->
                    Box(contentAlignment = Alignment.CenterStart) {
                        if (address.isEmpty()) SettingNote("https://")
                        field()
                    }
                })
            PantryButton("预览", Modifier.widthIn(min = 74.dp), primary = true, enabled = address.isNotBlank()) {
                focus.clearFocus()
                actions.inspect(address.trim())
            }
        }

        Text("已订阅 · ${sources.size}", Modifier.padding(top = 24.dp, bottom = 6.dp).semantics { heading() },
            style = ink(18, Pantry.jade))
        for (source in sources) key(source.namespace) {
            PantryRule()
            var expanded by rememberSaveable { mutableStateOf(false) }
            Text(source.name, Modifier.padding(top = 12.dp), style = ink(19, Pantry.ink))
            Text("@${source.namespace} · ${source.foods.size} 道" + if (source.offline) " · 离线" else " · 在线目录",
                Modifier.padding(vertical = 5.dp), fontSize = 15.sp, color = Pantry.jade)
            if (expanded) SourceInfo(source)
            else if (source.offline) SettingNote("要切回在线目录，请重新添加来源网址。")
            else Text(source.location, color = Pantry.hint, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                PantryLink(if (expanded) "收起" else "详情", Pantry.hint) { expanded = !expanded }
                if (!source.builtIn) PantryLink("取消订阅") { removing = source }
                else if (!source.official) PantryLink("官方地址") { actions.inspect(MARKET_OFFICIAL) }
                Spacer(Modifier.weight(1f))
                if (source.offline) PantryLink("重新导入 ZIP", Pantry.jade, actions::pickZip)
                else PantryLink("刷新目录", Pantry.jade) { actions.refresh(source) }
            }
        }
    }
    removing?.let { source ->
        val cancel = { removing = null }
        Sheet("取消订阅？", cancel, {
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                PantryButton("保留订阅", Modifier.weight(1f), action = cancel)
                PantryButton("取消订阅", Modifier.weight(1f), primary = true) {
                    removing = null
                    actions.unsubscribe(source)
                }
            }
        }) {
            Text("${source.name} · @${source.namespace}", style = ink(18, Pantry.ink))
            SettingNote("不再浏览这个来源或接收更新。已安装的餐品留在手机里，仍能离线抽取。", Modifier.padding(top = 8.dp))
        }
    }
}

@Composable
private fun SourceInfo(source: MarketSource, showAddress: Boolean = true) {
    Text("作者：${source.author}", color = Pantry.ink, fontSize = 15.sp)
    Text("许可：${source.license}", color = Pantry.ink, fontSize = 15.sp)
    if (source.description.isNotBlank()) SettingNote(source.description, Modifier.padding(top = 6.dp))
    if (source.homepage.isNotBlank()) SettingNote("主页：${source.homepage}", Modifier.padding(top = 6.dp))
    if (showAddress) SettingNote("目录第 ${source.revision} 版 · ${source.location}", Modifier.padding(top = 6.dp))
}

internal val MarketView.sourceAction: String
    get() {
        val next = requireNotNull(candidate)
        return when {
            next.offline -> if (replacing == null) "使用离线目录" else "确认使用 ZIP"
            replacing == null -> "确认订阅"
            replacing.endpoint != next.endpoint -> "确认换源"
            replacing !in sources -> "重新订阅"
            else -> "更新目录"
        }
    }

@Composable
internal fun MarketCandidate(view: MarketView, actions: MarketActions) {
    val source = requireNotNull(view.candidate)
    val current = view.replacing
    val foods = source.foods
    val switching = current != null && (source.offline || current.endpoint != source.endpoint)
    Sheet(if (switching) "更换餐品来源？" else "来源预览", actions::discardCandidate, {
        SheetActions(actions::discardCandidate, view.sourceAction, confirm = actions::subscribe)
    }) {
        view.error?.let { PantryError(it) }
        Text(source.name, style = ink(20, Pantry.ink))
        Text("@${source.namespace} · ${foods.size} 道 · 兼容 ${foods.count { it.compatible }} 道",
            Modifier.padding(vertical = 5.dp), color = Pantry.jade, fontSize = 15.sp)
        if (switching) {
            val caption = if (current in view.sources) "当前" else "上次"
            SettingNote("$caption：${current.location}" + if (current.offline) " · 第 ${current.revision} 版" else "")
        }
        Text((if (switching) "改用：" else "来源：") + source.location + " · 第 ${source.revision} 版",
            color = Pantry.jade, fontSize = 15.sp, lineHeight = 21.sp)
        Text("全部餐品文件共 ${marketSize(foods.sumOf { it.bytes })}", color = Pantry.ink, fontSize = 15.sp)
        Row(Modifier.fillMaxWidth().padding(vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            for (item in foods.take(3)) {
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) {
                    MarketPhoto(source, item, item.name, actions, Modifier.widthIn(max = 128.dp).fillMaxWidth().aspectRatio(1.26f))
                    Text(item.name, Modifier.padding(top = 4.dp), style = ink(15, Pantry.ink), maxLines = 2,
                        overflow = TextOverflow.Ellipsis)
                }
            }
        }
        when {
            switching && source.offline -> SettingNote("只使用信任的 ZIP。确认后从这份文件选装，已有餐品不会自动替换。")
            switching -> SettingNote("确认后从新地址检查更新。已安装的餐品不变，更新时还会再确认。")
            else -> SettingNote("确认后只保存目录，不会自动安装餐品。")
        }
        Spacer(Modifier.height(10.dp))
        SourceInfo(source, showAddress = false)
    }
}
