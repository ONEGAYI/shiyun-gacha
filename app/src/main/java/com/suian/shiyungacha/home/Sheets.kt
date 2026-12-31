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
import androidx.compose.ui.draw.rotate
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
            val gap = if (short) 5.dp else 10.dp
            Box(Modifier.matchParentSize().clickable(remember { MutableInteractionSource() },
                indication = null, onClick = close).clearAndSetSemantics {})
            Box(Modifier.padding(top = if (short) 4.dp else 16.dp)
                .widthIn(max = 520.dp).fillMaxWidth()
                .clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp))
                .background(Brush.linearGradient(listOf(Pantry.paper, Color(0xFFFFF9EB), Pantry.paper)))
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
                            }, Color(0x24BD8643), style = Stroke(1f))
                        }
                    }
                }
                Column(Modifier.fillMaxWidth().navigationBarsPadding()
                    .then(if (scrollAll) Modifier.verticalScroll(scroll) else Modifier)
                    .padding(horizontal = 18.dp)
                    .padding(top = if (short) 4.dp else 13.dp, bottom = if (short) 6.dp else 16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(title, Modifier.weight(1f).semantics { heading() }, style = ink(if (short) 22 else 24, Pantry.ink))
                        if (tally != null) {
                            Text(tally, Modifier.padding(end = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                                style = ink(16, Pantry.jade))
                        }
                        Box(Modifier.size(48.dp).clip(CircleShape)
                            .clickable(role = Role.Button, onClick = close)
                            .semantics { contentDescription = "关闭" }, contentAlignment = Alignment.Center) {
                            Mark(Symbol.Close, Pantry.hint, 21.dp)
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
        Text(text, fontSize = 16.sp, color = Pantry.jade, fontWeight = FontWeight.Medium)
    }
}

@Composable
internal fun SheetActions(cancel: () -> Unit, label: String, enabled: Boolean = true, confirm: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(74.dp), contentAlignment = Alignment.CenterStart) {
            PantryLink("取消", Pantry.hint, cancel)
        }
        PantryButton(label, Modifier.weight(1f), primary = true, enabled = enabled, action = confirm)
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
    Text(name, Modifier.padding(top = 18.dp, bottom = 6.dp).semantics { heading() }, style = ink(17, Pantry.jade))
}

@Composable
internal fun SettingLabel(title: String, description: String?, modifier: Modifier = Modifier) {
    Column(modifier.padding(vertical = 10.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Text(title, color = Pantry.ink, fontSize = 16.sp, fontWeight = FontWeight.Medium, lineHeight = 22.sp)
        if (description != null) SettingNote(description)
    }
}

@Composable
internal fun SettingNote(text: String, modifier: Modifier = Modifier) {
    Text(text, modifier, color = Pantry.hint, fontSize = 14.sp, lineHeight = 20.sp)
}

@Composable
internal fun SettingRadioMark(chosen: Boolean) {
    Box(Modifier.size(19.dp).border(1.dp, if (chosen) Pantry.jade else Pantry.hint, CircleShape)
        .padding(4.dp).background(if (chosen) Pantry.jade else Color.Transparent, CircleShape))
}

@Composable
internal fun SettingToggle(
    title: String, on: Boolean, description: String? = null, change: (Boolean) -> Unit,
) {
    Row(Modifier.fillMaxWidth().heightIn(min = 52.dp)
        .toggleable(on, role = Role.Switch, onValueChange = change),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        SettingLabel(title, description, Modifier.weight(1f))
        Box(Modifier.size(46.dp, 28.dp).clip(CircleShape).background(if (on) Pantry.jade else Color(0xff988f7e))
            .padding(4.dp), contentAlignment = if (on) Alignment.CenterEnd else Alignment.CenterStart) {
            Box(Modifier.size(20.dp).background(Pantry.paper, CircleShape))
        }
    }
}

@Composable
private fun Choices(titles: List<String>, selected: Int, pick: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().selectableGroup()) {
        titles.forEachIndexed { index, title ->
            val active = selected == index
            Box(Modifier.weight(1f).heightIn(min = 48.dp).selectable(active, role = Role.RadioButton) { pick(index) }
                .padding(2.dp).background(if (active) Pantry.jade else Pantry.soft, RoundedCornerShape(12.dp))
                .padding(vertical = 12.dp), contentAlignment = Alignment.Center) {
                Text(title, fontSize = 16.sp, color = if (active) Pantry.gilt else Pantry.ink)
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
    Sheet("设置", close, { PantryButton("完成", Modifier.fillMaxWidth(), primary = true, action = close) }) {
        if (packs != null) {
            val changes = packs.library?.let { book.dishUpdates(it).size } ?: 0
            val status = when {
                packs.library?.damage != null -> "有副本无法读取"
                changes > 0 -> "菜品可更新 · $changes 道"
                else -> null
            }
            Row(Modifier.fillMaxWidth().heightIn(min = 54.dp).clickable(role = Role.Button) {
                close()
                packs.show()
            }, verticalAlignment = Alignment.CenterVertically) {
                SettingLabel("资源包", "导入菜品和模型，新菜不会自动加入菜单。",
                    Modifier.weight(1f).padding(end = 10.dp))
                if (status != null) Text(status, Modifier.padding(end = 8.dp),
                    color = Pantry.seal, fontSize = 14.sp)
                Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 15.dp) }
            }
            Divider()
        }
        Section("一餐能抽到两份相同的菜吗？")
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
                            SettingRadioMark(chosen)
                            Spacer(Modifier.width(6.dp))
                            Text(label, fontSize = 15.sp, color = if (chosen) Pantry.jade else Pantry.ink,
                                fontWeight = if (chosen) FontWeight.SemiBold else FontWeight.Normal)
                        }
                    }
                }
            }
        }
        SettingNote(rules.repeat.explanation(), Modifier.padding(bottom = 12.dp)
            .semantics { liveRegion = LiveRegionMode.Polite })
        Divider()
        SettingToggle("最近吃过的少来点", rules.recent,
            "只看这套菜单的食记，仍可能抽到。") { change(rules.copy(recent = it)) }
        if (rules.recent) {
            MeasureRow("参考最近几天", "天", rules.days, rules.days > 1, rules.days < 365) {
                change(rules.copy(days = it))
            }
            MeasureRow("抽取比重降低", "%", rules.reduction, rules.reduction > 1, rules.reduction < 99) {
                change(rules.copy(reduction = it))
            }
            SettingNote("天数包含今天。同一道菜吃多次也只降低一次。", Modifier.padding(bottom = 12.dp))
        }
        Divider()
        Section("抽取演出")
        SettingToggle("背景配乐", rules.music) { change(rules.copy(music = it)) }
        SettingToggle("动作音效", rules.effects) { change(rules.copy(effects = it)) }
        Spacer(Modifier.height(8.dp))
        Text("演出画质", Modifier.padding(bottom = 8.dp), color = Pantry.ink, fontSize = 16.sp, fontWeight = FontWeight.Medium)
        Choices(Quality.entries.map { it.title }, book.quality.ordinal) {
            home.settings(book.copy(quality = Quality.entries[it]))
        }
        SettingNote(book.quality.explanation(), Modifier.padding(top = 6.dp, bottom = 12.dp)
            .semantics { liveRegion = LiveRegionMode.Polite })
        Divider()
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = report),
            verticalAlignment = Alignment.CenterVertically) {
            SettingLabel("演出性能记录", "查看本机最近 10 次演出的帧间隔和发热情况。", Modifier.weight(1f).padding(end = 8.dp))
            Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 15.dp) }
        }
    }
}
