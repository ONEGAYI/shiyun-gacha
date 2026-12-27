package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
private fun Step(description: String, glyph: String, enabled: Boolean, action: () -> Unit) {
    Box(Modifier.size(48.dp).clip(CircleShape)
        .clickable(enabled, role = Role.Button, onClick = action)
        .semantics { contentDescription = description }
        .padding(6.dp).border(1.dp, if (enabled) Ochre else Rule, CircleShape),
        contentAlignment = Alignment.Center) {
        Text(glyph, Modifier.clearAndSetSemantics {}, style = ink(23, if (enabled) Vermilion else Rule))
    }
}

@Composable
internal fun MeasureRow(label: String, suffix: String, value: Int, minus: Boolean, plus: Boolean,
                        hint: String? = null, change: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 50.dp), verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f, fill = false), style = ink(17), maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (hint != null) Text(hint, Modifier.padding(start = 6.dp), style = ink(14, Ochre), maxLines = 1)
        }
        Step(label + "减一", "−", minus) { change(value - 1) }
        Box(Modifier.widthIn(min = 42.dp), contentAlignment = Alignment.Center) {
            Text(value.toString() + suffix, style = ink(17, if (value > 0) Vermilion else Ochre))
        }
        Step(label + "加一", "＋", plus) { change(value + 1) }
    }
}

@Composable
private fun Tab(label: String, active: Boolean, click: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(15.dp))
        .clickable(role = Role.Button, onClick = click).semantics { selected = active }
        .padding(vertical = 3.dp)
        .background(if (active) Vermilion else Color(0x1E8C6335), RoundedCornerShape(15.dp))
        .padding(horizontal = 14.dp, vertical = 11.dp), contentAlignment = Alignment.Center) {
        Text(label, style = ink(16, if (active) Paper else Ink))
    }
}

@Composable
private fun TextButton(label: String, enabled: Boolean = true, tap: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(10.dp))
        .clickable(enabled, role = Role.Button, onClick = tap).padding(horizontal = 7.dp),
        contentAlignment = Alignment.Center) {
        Text(label, style = ink(16, if (enabled) Vermilion else Ochre.copy(alpha = .58f)))
    }
}

@Composable
private fun ShortageBox(issue: Shortage, home: HomeControl, amount: PortionEdit, canAdd: Boolean) {
    Column(Modifier.fillMaxWidth().background(Color(0x19B14120), RoundedCornerShape(14.dp))
        .padding(horizontal = 10.dp).padding(top = 8.dp)) {
        Text(issue.message, Modifier.semantics { liveRegion = LiveRegionMode.Polite }, style = ink(16, Vermilion))
        Row(Modifier.horizontalScroll(rememberScrollState())) {
            if (canAdd) TextButton("去加菜", tap = home::supply)
            issue.suggested?.takeIf { it.isNotEmpty() }?.let { counts ->
                TextButton("减到 " + counts.values.sum() + " 份") {
                    home.tune(amount.copy(single = false, counts = counts, allowRepeat = false, preset = null))
                }
            }
            if (issue.mayRepeat) TextButton("这次允许重复") { home.tune(amount.copy(allowRepeat = true)) }
        }
    }
}

@Composable
private fun PresetName(home: HomeControl, menu: MealMenu, amount: PortionEdit, enabled: Boolean) {
    val focus = LocalFocusManager.current
    val name = amount.name.trim()
    val exists = menu.presets.any { it.name == name }
    val valid = enabled && name.hasVisibleName()
    fun save() {
        if (valid) {
            focus.clearFocus()
            home.keepPreset()
        }
    }
    Row(Modifier.fillMaxWidth().heightIn(min = 58.dp), verticalAlignment = Alignment.CenterVertically) {
        BasicTextField(amount.name, {
            val text = it.singleLineName()
            if (text.length <= 12) home.tune(amount.copy(name = text))
        }, Modifier.weight(1f).heightIn(min = 48.dp).semantics { contentDescription = "搭配名称" }
            .border(1.dp, Rule, RoundedCornerShape(12.dp)).padding(horizontal = 10.dp),
            singleLine = true, textStyle = ink(16),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { save() }),
            decorationBox = { input ->
                Box(contentAlignment = Alignment.CenterStart) {
                    if (amount.name.isEmpty()) Text("搭配名，如赶车", style = ink(16, Ochre))
                    input()
                }
            })
        TextButton(if (exists) "更新搭配" else "存为常用", valid, ::save)
    }
}

@Composable
internal fun PortionSheet(home: HomeControl, panel: Measure) {
    val route = home.path
    val menu = route.menu ?: return
    val value = panel.amount
    val issue = remember(menu, value.combination, value.allowRepeat, home.book.rules) {
        if (value.amount < 1) null else home.shortage(menu, value.combination, value.allowRepeat)
    }
    val valid = value.amount > 0 && route.lostGroups.isEmpty()
    val use = if (route.basket == null) "按搭配开抽" else "用这份搭配"
    val ordinary = menu.presets.firstOrNull { it.name == value.preset && it == value.combination }
    Sheet("这餐怎么搭", home::closePanel, {
        home.notice?.let { Text(it.label, style = ink(16, Vermilion)) }
        if (issue != null) ShortageBox(issue, home, value, route.lostGroups.isEmpty())
        SheetActions(home::closePanel, use, valid && issue == null && !home.busy, home::usePortions)
    }, tally = "共 " + value.amount + " 份") {
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Tab("任选一份", value.single) { home.tune(PortionEdit.from(Combination())) }
            menu.presets.forEach { plan ->
                Tab(plan.name, ordinary == plan) { home.tune(PortionEdit.from(plan)) }
            }
        }
        if (ordinary != null) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("常用 · " + ordinary.name, Modifier.weight(1f), style = ink(16, Ochre), maxLines = 1, overflow = TextOverflow.Ellipsis)
                TextButton("移除搭配") { home.removePreset(ordinary.name) }
            }
        }
        if (value.allowRepeat) {
            TextButton("已允许本次补足 · 取消") { home.tune(value.copy(allowRepeat = false)) }
        }
        Box(Modifier.fillMaxWidth().padding(vertical = 9.dp).height(1.dp).background(Rule))
        menu.categories.forEach { group ->
            val count = if (value.single) 0 else value.counts[group.id] ?: 0
            val available = menu.dishes.count { group.id in it.groups || (group.id == "未分类" && it.groups.isEmpty()) }
            MeasureRow(group.name, "", count, count > 0, true, "$available 道") {
                home.tune(value.adjust(group.id, it))
            }
        }
        route.lostGroups.forEach { id ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("已删除分类 · " + value.counts[id] + " 份", Modifier.weight(1f), style = ink(16, Vermilion))
                TextButton("移除这份") { home.tune(value.adjust(id, 0)) }
            }
        }
        if (value.single) {
            Text("从全部菜品里任选一道。点分类右边的加号，改成按类搭配。",
                Modifier.padding(vertical = 8.dp), style = ink(15, Ochre))
        } else {
            PresetName(home, menu, value, valid)
        }
    }
}
