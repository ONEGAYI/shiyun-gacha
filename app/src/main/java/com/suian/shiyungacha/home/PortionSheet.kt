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
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.draw.rotate

@Composable
private fun Step(description: String, glyph: String, enabled: Boolean, action: () -> Unit) {
    Box(Modifier.size(48.dp).clip(CircleShape)
        .clickable(enabled, role = Role.Button, onClick = action)
        .semantics { contentDescription = description }
        .padding(6.dp).border(1.dp, if (enabled) Pantry.jade else Pantry.edge, CircleShape),
        contentAlignment = Alignment.Center) {
        Text(glyph, Modifier.clearAndSetSemantics {}, fontSize = 21.sp, color = if (enabled) Pantry.jade else Rule)
    }
}

@Composable
internal fun MeasureRow(label: String, suffix: String, value: Int, minus: Boolean, plus: Boolean,
                        hint: String? = null, edit: (() -> Unit)? = null, change: (Int) -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 50.dp), verticalAlignment = Alignment.CenterVertically) {
        val action = if (edit == null) Modifier else Modifier.heightIn(min = 48.dp)
            .clickable(role = Role.Button, onClickLabel = "编辑${label}的条件", onClick = edit)
        Row(Modifier.weight(1f).then(action), verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f, fill = false), color = Pantry.ink, fontSize = 16.sp, fontWeight = if (value > 0) FontWeight.SemiBold else FontWeight.Normal, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (hint != null) Text(hint, Modifier.padding(start = 6.dp), color = Pantry.hint, fontSize = 14.sp, maxLines = 1)
            if (edit != null) {
                Spacer(Modifier.width(7.dp))
                Mark(Symbol.Pen, Pantry.jade, 16.dp)
            }
        }
        Step(label + "减一", "−", minus) { change(value - 1) }
        Box(Modifier.widthIn(min = 42.dp), contentAlignment = Alignment.Center) {
            Text(value.toString() + suffix, style = ink(17, if (value > 0) Pantry.jade else Pantry.hint))
        }
        Step(label + "加一", "＋", plus) { change(value + 1) }
    }
}

@Composable
private fun Tab(label: String, active: Boolean, click: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(15.dp))
        .clickable(role = Role.Button, onClick = click).semantics { selected = active }
        .padding(vertical = 3.dp)
        .background(if (active) Pantry.jade else Pantry.soft, RoundedCornerShape(15.dp))
        .padding(horizontal = 14.dp, vertical = 11.dp), contentAlignment = Alignment.Center) {
        Text(label, fontSize = 15.sp, color = if (active) Pantry.gilt else Pantry.ink)
    }
}

@Composable
private fun TextButton(label: String, enabled: Boolean = true, tap: () -> Unit) {
    Box(Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp).clip(RoundedCornerShape(10.dp))
        .clickable(enabled, role = Role.Button, onClick = tap).padding(horizontal = 7.dp),
        contentAlignment = Alignment.Center) {
        Text(label, fontSize = 15.sp, color = if (enabled) Pantry.jade else Pantry.hint.copy(alpha = .65f))
    }
}

@Composable
private fun ShortageBox(issue: Shortage, home: HomeControl, amount: PortionEdit, change: (PortionEdit) -> Unit) {
    Column(Modifier.fillMaxWidth().background(Color(0x19B14120), RoundedCornerShape(14.dp))
        .padding(horizontal = 10.dp).padding(top = 8.dp)) {
        Text(issue.message, Modifier.semantics { liveRegion = LiveRegionMode.Polite }, style = ink(16, Vermilion))
        Row(Modifier.horizontalScroll(rememberScrollState())) {
            TextButton("去加菜", tap = home::supply)
            issue.suggested?.takeIf { it.isNotEmpty() }?.let { counts ->
                TextButton("减到 " + counts.values.sum() + " 份") {
                    change(amount.reduceTo(counts))
                }
            }
            if (issue.mayRepeat) TextButton("这次允许重复") { home.tune(amount.copy(allowRepeat = true)) }
        }
    }
}

@Composable
private fun ConditionSummary(summary: String, clear: String, edit: () -> Unit, remove: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1f).heightIn(min = 48.dp).clickable(role = Role.Button,
            onClickLabel = "编辑条件", onClick = edit).padding(vertical = 5.dp),
            contentAlignment = Alignment.CenterStart) {
            Text(summary, fontSize = 15.sp, color = Pantry.jade)
        }
        TextButton(clear, tap = remove)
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
    val choices = remember(menu) { ConditionChoices(menu) }
    val plan = value.combination
    val ordinary = menu.presets.firstOrNull { it.name == value.preset && it == plan }
    fun change(next: PortionEdit) {
        // 预填原名方便更新；只有点「更新搭配」才会写回常用。
        home.tune(if (ordinary != null && next.preset == null && next.name.isEmpty())
            next.copy(name = ordinary.name) else next)
    }
    val scroll = rememberScrollState()
    var editing by remember(panel.key) { mutableStateOf<ConditionTarget?>(null) }
    val target = editing
    if (target != null) {
        ConditionSheet(choices, value, target, { editing = null }) {
            change(it)
            editing = null
        }
        return
    }
    val supported = remember(menu, plan) { menu.supports(plan) }
    val valid = value.amount > 0 && route.lostGroups.isEmpty() && supported
    val issue = remember(menu, plan, valid, value.allowRepeat, home.book.rules) {
        if (valid) home.shortage(menu, plan, value.allowRepeat) else null
    }
    val eligible = remember(choices, value.whole, value.sameFacet) {
        choices.eligible(value.whole, value.sameFacet)
    }
    val byCategory = choices.facets.any { it.id == PickerAxis.GROUP.id }
    val use = if (route.basket == null) "按搭配开抽" else "用这份搭配"
    Sheet("这餐怎么搭", home::closePanel, {
        home.notice?.let { Text(it.label, style = ink(16, Vermilion)) }
        if (!supported && value.amount > 0) Text("有分类或标签已失效，请修改或移除。", style = ink(16, Vermilion))
        if (issue != null) ShortageBox(issue, home, value, ::change)
        SheetActions(home::closePanel, use, valid && issue == null && !home.busy, home::usePortions)
    }, scroll, tally = "共 " + value.amount + " 份") {
        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Tab("任选一份", value.single && !value.hasWholeConditions && ordinary == null) {
                home.tune(PortionEdit.from(Combination()))
            }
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
        if (choices.facets.isNotEmpty() || value.hasWholeConditions) {
            Row(Modifier.padding(top = 10.dp).fillMaxWidth().clip(RoundedCornerShape(13.dp))
                .background(Pantry.soft).clickable(role = Role.Button) { editing = ConditionTarget.Whole }
                .heightIn(min = 54.dp).padding(horizontal = 12.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (value.hasWholeConditions) Text("整餐条件", style = ink(16, Pantry.ink))
                else SettingLabel("整餐条件", "这一餐的每份菜都要符合。", Modifier.weight(3f))
                Text(if (value.hasWholeConditions) choices.summary(value.whole, value.sameFacet) else "不限",
                    Modifier.weight(1f), color = if (value.hasWholeConditions) Pantry.jade else Pantry.hint, fontSize = 14.sp,
                    textAlign = androidx.compose.ui.text.style.TextAlign.End)
                if (value.hasWholeConditions) TextButton("清除") { change(value.withWhole(TagRule(), null)) }
                else Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 15.dp) }
            }
        }
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("按份搭配", Modifier.weight(1f).semantics { heading() }, style = ink(17, Pantry.jade))
            TextButton("＋ 按条件加份") { editing = ConditionTarget.Part() }
        }
        PantryRule()
        value.conditionRows().forEachIndexed { index, (id, rule, count) ->
            val available = if (choices.canUse(rule, null)) eligible.count(rule::matches) else 0
            val edit = { editing = ConditionTarget.Part(id) }
            val label = if (id == null) "任选" else "条件 ${index + 1}"
            MeasureRow(label, "", count, id != null, true, "$available 道", edit) {
                change(value.withPart(id, rule, it))
            }
            if (id != null) {
                ConditionSummary(choices.summary(rule), "移除这项", edit) { change(value.adjust(id, 0)) }
            }
            Box(Modifier.fillMaxWidth().height(1.dp).background(Rule))
        }
        if (byCategory) menu.categories.forEach { group ->
            val count = value.categoryCount(group.id)
            val available = eligible.count { group.id in it }
            val edit = if (count == 0) null else ({ editing = ConditionTarget.Part(group.id) })
            MeasureRow(group.name, "", count, count > 0, true, "$available 道", edit) {
                change(value.withCategoryCount(group.id, it))
            }
        }
        val missing = if (byCategory) route.lostGroups else value.counts.keys - value.parts.keys
        missing.forEach { id ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                val label = menu.categories.find { it.id == id }?.let { it.name + "已停用" } ?: "已删除分类"
                Text("$label · " + value.counts[id] + " 份", Modifier.weight(1f), style = ink(16, Vermilion))
                TextButton("移除这份") { change(value.adjust(id, 0)) }
            }
        }
        if (value.single && !value.hasWholeConditions) {
            val hint = if (byCategory) "不指定份数时，从全部菜品里任选一道。" else "从全部菜品里任选一道。"
            Text(hint, Modifier.padding(vertical = 10.dp), fontSize = 14.sp, color = Pantry.hint)
        } else if (value.amount == 0 && value.hasWholeConditions) {
            TextButton("只按整餐条件抽一份") { change(value.copy(single = true)) }
        }
        if (!value.single || value.hasWholeConditions || value.name.isNotEmpty()) {
            PantryRule()
            Spacer(Modifier.height(8.dp))
            PresetName(home, menu, value, valid)
        }
    }
}
