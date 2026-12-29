package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

internal val Paper = Color(0xFFFFF0DB)
internal val Rule = Color(0x548C6335)
internal fun ink(size: Int, tone: Color = Ink) = TextStyle(color = tone, fontSize = size.sp,
    fontWeight = FontWeight.Bold, fontFamily = FontFamily.Serif)

@Composable
internal fun Sheet(
    title: String,
    close: () -> Unit,
    footer: @Composable () -> Unit,
    scroll: ScrollState = rememberScrollState(),
    tally: String? = null,
    body: @Composable ColumnScope.() -> Unit,
) {
    Dialog(close, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        BoxWithConstraints(Modifier.fillMaxSize().statusBarsPadding().displayCutoutPadding().imePadding(),
            contentAlignment = Alignment.BottomCenter) {
            val short = maxHeight < 612.dp
            // 横屏键盘可能只留下不足一行的正文空间，此时允许连同标题和按钮一起滚动。
            val scrollAll = maxHeight < 210.dp
            val gap = if (short) 4.dp else 12.dp
            Box(Modifier.matchParentSize().clickable(remember { MutableInteractionSource() },
                indication = null, onClick = close).clearAndSetSemantics {})
            Box(Modifier.padding(top = if (short) 4.dp else 16.dp)
                .widthIn(max = 520.dp).fillMaxWidth()
                .clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp))
                .background(Brush.linearGradient(listOf(Paper, Color(0xFFF9E6CA), Paper)))
                .pointerInput(Unit) { detectTapGestures { } }
                .semantics { paneTitle = title }) {
                Canvas(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(70.dp)) {
                    scale(size.width / 400f, size.height / 70f, Offset.Zero) {
                        for (line in 0..3) {
                            val dy = line * 6f
                            drawPath(Path().apply {
                                moveTo(0f, 14f + dy)
                                cubicTo(60f, -14f + dy, 121f, 21f + dy, 92f, 26f + dy)
                                cubicTo(78f, 45f + dy, 146f, 20f + dy, 165f, 42f + dy)
                                cubicTo(192f, 62f + dy, 216f, 25f + dy, 271f, 39f + dy)
                                cubicTo(320f, 55f + dy, 281f, 8f + dy, 329f, 20f + dy)
                                cubicTo(367f, 29f + dy, 340f, 0f + dy, 400f, 5f + dy)
                            }, Color(0x62BD8643), style = Stroke(1f))
                        }
                    }
                }
                Column(Modifier.fillMaxWidth().navigationBarsPadding()
                    .then(if (scrollAll) Modifier.verticalScroll(scroll) else Modifier)
                    .padding(horizontal = 22.dp)
                    .padding(top = if (short) 4.dp else 13.dp, bottom = if (short) 6.dp else 24.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(title, Modifier.weight(1f).semantics { heading() }, style = ink(if (short) 25 else 30))
                        if (tally != null) {
                            Text(tally, Modifier.padding(end = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                                style = ink(17, Vermilion))
                        }
                        Box(Modifier.size(48.dp).clip(CircleShape)
                            .clickable(role = Role.Button, onClick = close)
                            .semantics { contentDescription = "关闭" }, contentAlignment = Alignment.Center) {
                            Mark(Symbol.Close, Ink, 24.dp)
                        }
                    }
                    Spacer(Modifier.height(gap))
                    val area = if (scrollAll) Modifier else Modifier.weight(1f, fill = false).verticalScroll(scroll)
                    Column(area.fillMaxWidth(), content = body)
                    Spacer(Modifier.height(gap))
                    footer()
                }
            }
        }
    }
}

@Composable
private fun Divider() {
    Box(Modifier.fillMaxWidth().height(1.dp).background(Rule))
}

@Composable
private fun FlatAction(text: String, action: () -> Unit) {
    Box(Modifier.fillMaxWidth().heightIn(min = 54.dp)
        .clickable(role = Role.Button, onClick = action), contentAlignment = Alignment.Center) {
        Text(text, style = ink(21, Vermilion))
    }
}

@Composable
internal fun SheetActions(cancel: () -> Unit, label: String, enabled: Boolean = true, confirm: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(72.dp)) { FlatAction("取消", cancel) }
        Box(Modifier.weight(1f)) { LacquerButton(label, true, enabled, confirm) }
    }
}

@Composable
internal fun ArchiveSheet(home: HomeControl) {
    Sheet("旧版菜单", { home.show(null) }, {}) {
        home.book.oldMenus.forEach { old ->
            val names = home.room?.pending(old.id).orEmpty()
            Text(old.name, style = ink(20))
            Text(old.dishes.joinToString("、") { it.name }.ifEmpty { "还没加菜" },
                Modifier.padding(vertical = 7.dp), style = ink(16, Ochre))
            if (names.isNotEmpty()) {
                Text("待选 · " + names.joinToString("、"), style = ink(16, Vermilion))
                FlatAction("接着选") {
                    home.show(null)
                    home.resume(old)
                }
            }
            FlatAction("编辑这套菜单") { home.edit(old.id) }
            Divider()
        }
    }
}

@Composable
private fun Section(name: String) {
    Text(name, Modifier.padding(top = 12.dp, bottom = 4.dp).semantics { heading() }, style = ink(18, Ochre))
}

@Composable
private fun SettingToggle(title: String, on: Boolean, change: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp)
        .toggleable(on, role = Role.Switch, onValueChange = change), verticalAlignment = Alignment.CenterVertically) {
        Text(title, Modifier.weight(1f), style = ink(17))
        Box(Modifier.size(54.dp, 31.dp).clip(CircleShape).background(if (on) Vermilion else Color(0xff867a68))
            .padding(4.dp), contentAlignment = if (on) Alignment.CenterEnd else Alignment.CenterStart) {
            Box(Modifier.size(23.dp).background(Paper, CircleShape))
        }
    }
}

@Composable
private fun Choices(titles: List<String>, selected: Int, pick: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().selectableGroup()) {
        titles.forEachIndexed { index, title ->
            val active = selected == index
            Box(Modifier.weight(1f).heightIn(min = 48.dp).selectable(active, role = Role.RadioButton) { pick(index) }
                .padding(2.dp).background(if (active) Vermilion else Color(0x168C6335), RoundedCornerShape(12.dp))
                .padding(vertical = 12.dp), contentAlignment = Alignment.Center) {
                Text(title, style = ink(16, if (active) Paper else Ink))
            }
        }
    }
}

@Composable
internal fun SettingsSheet(home: HomeControl, packs: PackTransferState?, report: () -> Unit) {
    val book = home.book
    val rules = book.rules
    val close = { home.show(null) }
    fun change(next: TableRules) = home.settings(book.copy(rules = next))
    Sheet("设置", close, { FlatAction("完成", close) }) {
        if (packs != null) {
            val changes = packs.library?.let { book.categoryChanges(it).size } ?: 0
            val status = when {
                packs.library?.damage != null -> "有副本无法读取"
                changes > 0 -> "分类待查看 · $changes 项"
                else -> "管理与导入"
            }
            Row(Modifier.fillMaxWidth().heightIn(min = 54.dp).clickable(role = Role.Button) {
                close()
                packs.show()
            }, verticalAlignment = Alignment.CenterVertically) {
                Text("资源包", Modifier.weight(1f), style = ink(18, Ochre))
                Text(status, style = ink(16, Vermilion))
            }
            Divider()
        }
        Section("同一餐可以重复吗")
        val labels = listOf("不够时先问我", "不够才补", "自由重复", "绝不重复")
        Column(Modifier.selectableGroup()) {
            labels.chunked(2).forEachIndexed { row, pair ->
                Row {
                    pair.forEachIndexed { i, label ->
                        val rule = RepeatRule.entries[row * 2 + i]
                        val chosen = rules.repeat == rule
                        Row(Modifier.weight(1f).heightIn(min = 50.dp)
                            .selectable(chosen, role = Role.RadioButton) { change(rules.copy(repeat = rule)) }
                            .padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(19.dp).border(1.dp, if (chosen) Vermilion else Ochre, CircleShape)
                                .padding(4.dp).background(if (chosen) Vermilion else Color.Transparent, CircleShape))
                            Spacer(Modifier.width(6.dp))
                            Text(label, style = ink(16, if (chosen) Vermilion else Ink))
                        }
                    }
                }
            }
        }
        Divider()
        SettingToggle("最近吃过的少来点", rules.recent) { change(rules.copy(recent = it)) }
        if (rules.recent) {
            MeasureRow("最近", "天", rules.days, rules.days > 1, rules.days < 365) {
                change(rules.copy(days = it))
            }
            MeasureRow("机会降低", "%", rules.reduction, rules.reduction > 1, rules.reduction < 99) {
                change(rules.copy(reduction = it))
            }
            Text("按自然日看这套菜单的食记，同一道菜只降一次。", Modifier.padding(bottom = 12.dp), style = ink(15, Ochre))
        }
        Divider()
        Section("演出")
        SettingToggle("音乐", rules.music) { change(rules.copy(music = it)) }
        SettingToggle("音效", rules.effects) { change(rules.copy(effects = it)) }
        Section("画质")
        Choices(Quality.entries.map { it.title }, book.quality.ordinal) {
            home.settings(book.copy(quality = Quality.entries[it]))
        }
        FlatAction("实测记录", report)
    }
}
