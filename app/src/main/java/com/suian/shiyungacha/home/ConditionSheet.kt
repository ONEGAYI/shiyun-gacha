package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.text.font.FontWeight

internal sealed interface ConditionTarget {
    data object Whole : ConditionTarget
    data class Part(val row: String? = null) : ConditionTarget
}

@Composable
private fun ConditionModes(mode: ConditionMode, change: (ConditionMode) -> Unit) {
    Row(Modifier.fillMaxWidth().selectableGroup().background(Pantry.soft, RoundedCornerShape(12.dp))
        .padding(3.dp)) {
        ConditionMode.entries.forEach { item ->
            val on = item == mode
            Box(Modifier.weight(1f).heightIn(min = 48.dp).clip(RoundedCornerShape(12.dp))
                .background(if (on) Pantry.jade else Pantry.soft)
                .selectable(on, role = Role.Tab) { change(item) }, contentAlignment = Alignment.Center) {
                Text(item.label, color = if (on) Pantry.gilt else Pantry.ink,
                    fontSize = 15.sp, fontWeight = if (on) FontWeight.Bold else FontWeight.Normal)
            }
        }
    }
    val hint = when (mode) {
        ConditionMode.ALL -> "每道菜都要带有选中的全部标签。"
        ConditionMode.ANY -> "有任意一个选中的标签即可。"
        ConditionMode.NONE -> "带有任一选中标签的菜都不抽。"
    }
    Text(hint, Modifier.padding(top = 7.dp), fontSize = 14.sp, color = Pantry.hint)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ConditionTags(facet: DishFacet, rule: TagRule, mode: ConditionMode, change: (TagRule) -> Unit) {
    var limit by remember(facet.id) { mutableIntStateOf(12) }
    val single = facet.single && mode == ConditionMode.ALL
    Text(facet.name + if (single) " · 单选" else "", Modifier.padding(top = 12.dp).semantics { heading() },
        style = ink(16, Pantry.ink))
    FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        facet.tags.entries.forEachIndexed { index, (id, label) ->
            val owner = ConditionMode.entries.firstOrNull { id in it.tags(rule) }
            if (index < limit || owner != null) {
                val title = if (owner != null && owner != mode) owner.label + "·" + label else label
                PantryTag(title, owner == mode) { change(rule.toggleCondition(facet, id, mode)) }
            }
        }
        if (facet.tags.size > limit) PantryLink("更多 · 共 ${facet.tags.size} 个", Pantry.jade) { limit += 24 }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun ConditionSheet(
    choices: ConditionChoices, value: PortionEdit, target: ConditionTarget,
    close: () -> Unit, apply: (PortionEdit) -> Unit,
) {
    val whole = target == ConditionTarget.Whole
    val row = (target as? ConditionTarget.Part)?.row
    var rule by remember { mutableStateOf(if (whole) value.whole else value.partRule(row)) }
    var shared by remember { mutableStateOf(if (whole) value.sameFacet else null) }
    var count by remember { mutableIntStateOf(row?.let { value.counts[it] } ?: 1) }
    var mode by remember {
        mutableStateOf(ConditionMode.entries.firstOrNull { it.tags(rule).isNotEmpty() } ?: ConditionMode.ALL)
    }
    val valid = choices.canUse(rule, shared)
    val available = remember(choices, rule, shared, value) {
        if (whole) choices.eligible(rule, shared, budgetFen = value.budgetFen).size
        else choices.eligible(value.whole, value.sameFacet, rule, value.budgetFen).size
    }
    val action = when {
        whole -> "应用整餐条件"
        row == null -> "加到这餐"
        else -> "应用修改"
    }
    Sheet(if (whole) "整餐条件" else "每份条件", close, {
        Row(verticalAlignment = Alignment.CenterVertically) {
            val note = when {
                !valid -> "有条件已失效，请清空重选"
                value.budgetFen != null -> "单份可选 · $available 道"
                !whole && rule.refs.isEmpty() -> "任选 · $available 道"
                else -> "符合条件 · $available 道"
            }
            Text(note, Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite },
                fontSize = 15.sp, color = if (valid && available > 0) Pantry.hint else Pantry.seal)
            if (rule.refs.isNotEmpty() || shared != null) PantryLink("清空条件", Pantry.jade) { rule = TagRule(); shared = null }
        }
        SheetActions(close, action, valid) {
            apply(if (whole) value.withWhole(rule, shared) else value.withPart(row, rule, count))
        }
    }) {
        if (whole && choices.facets.isNotEmpty()) {
            Text("整餐共用的标签", Modifier.semantics { heading() }, style = ink(17, Pantry.ink))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                PantryTag("不限", shared == null) { shared = null }
                choices.facets.forEach { facet ->
                    PantryTag("同一" + facet.name, shared == facet.id) {
                        shared = facet.id.takeUnless { it == shared }
                    }
                }
            }
            val common = choices.facets.find { it.id == shared }
            SettingNote(when (common?.name) {
                null -> "选一组，让每份菜都带有这组中的同一个标签。"
                "店铺", "餐厅" -> "这餐的菜都来自同一家店，哪家由抽签决定。"
                else -> "每份菜至少有一个相同的「${common.name}」标签。"
            }, Modifier.padding(top = 4.dp))
            Spacer(Modifier.height(14.dp))
            PantryRule()
            Spacer(Modifier.height(14.dp))
        } else if (!whole) {
            MeasureRow("份数", "份", count, count > 1, true) { count = it }
            val scope = when {
                value.hasWholeConditions -> "整餐条件：" + choices.summary(value.whole, value.sameFacet)
                value.budgetFen != null -> "不选标签，就在预算内任选。"
                else -> "不选标签，就从整套菜单里任选。"
            }
            Text(scope, Modifier.padding(bottom = 12.dp), fontSize = 14.sp, color = Pantry.hint)
        }
        value.budgetFen?.let {
            SettingNote("整餐不超过 " + formatFen(it) + "，未标价的菜不参与。", Modifier.padding(bottom = 12.dp))
        }
        if (choices.facets.isNotEmpty()) {
            ConditionModes(mode) { mode = it }
            choices.facets.forEach { facet -> ConditionTags(facet, rule, mode) { rule = it } }
        }
        if (choices.facets.isEmpty()) Text("在「管理标签」里选一个有标签的组，到「组设置」选「${TagUse.DRAW.title}」。",
            Modifier.padding(vertical = 10.dp), color = Pantry.hint, fontSize = 15.sp)
    }
}
