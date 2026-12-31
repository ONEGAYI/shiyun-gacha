package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun ColumnTabs(
    columns: PickerColumns, selected: String, filtered: Set<String>, select: (String) -> Unit,
    save: (PickerLayout) -> Unit,
) {
    if (columns.visible.isEmpty()) return
    var arranging by rememberSaveable { mutableStateOf(false) }
    if (arranging) ArrangeColumns(columns, { arranging = false }) {
        save(it)
        arranging = false
    }
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        BoxWithConstraints(Modifier.weight(1f)) {
            val tabs = columns.visible.values.toList()
            val width = (maxWidth / tabs.size).coerceIn(48.dp, 132.dp)
            val scroll = rememberLazyListState()
            LaunchedEffect(selected, tabs.map { it.id }) {
                val index = tabs.indexOfFirst { it.id == selected }
                val view = scroll.layoutInfo
                if (index >= 0 && view.visibleItemsInfo.none {
                        it.index == index && it.offset >= 0 && it.offset + it.size <= view.viewportEndOffset
                    }) scroll.scrollToItem(index)
            }
            LazyRow(Modifier.fillMaxWidth().selectableGroup(), state = scroll) {
                items(tabs, key = { it.id }) { tab ->
                    val current = selected == tab.id
                    Box(Modifier.widthIn(min = width, max = 190.dp).heightIn(min = 48.dp)
                        .selectable(current, role = Role.Tab) { select(tab.id) }
                        .semantics { if (tab.id in filtered) stateDescription = "已筛选" }
                        .padding(horizontal = 8.dp), contentAlignment = Alignment.Center) {
                        Box {
                            Text(tab.label, color = if (current) Pantry.seal else Pantry.hint, fontSize = 16.sp,
                                maxLines = 1, overflow = TextOverflow.Ellipsis,
                                fontWeight = if (current) FontWeight.Bold else FontWeight.Normal)
                            if (tab.id in filtered) Box(Modifier.align(Alignment.TopEnd).offset(x = 6.dp, y = 1.dp)
                                .size(5.dp).background(Pantry.seal, CircleShape))
                        }
                        if (current) Box(Modifier.align(Alignment.BottomCenter).padding(bottom = 3.dp)
                            .size(32.dp, 4.dp).rotate(-3f).background(Pantry.seal, RoundedCornerShape(80, 15, 60, 10)))
                    }
                }
            }
        }
        Box(Modifier.width(1.dp).height(20.dp).background(Pantry.edge))
        PantryLink("分栏", Pantry.jade) { arranging = true }
    }
}

@Composable
private fun ArrangeColumns(columns: PickerColumns, close: () -> Unit, save: (PickerLayout) -> Unit) {
    var stored by rememberSaveable {
        // 原来唯一可见的分栏被停用时，本次编辑从实际显示的分栏开始。
        mutableStateOf(columns.layout.copy(hidden = columns.layout.hidden - columns.visible.keys).encode())
    }
    val draft = remember(stored) { PickerLayout.decode(stored) }
    val order = draft.order.mapNotNull { columns.all[it] }
    val visible = order.count { it.id !in draft.hidden }
    var limit by rememberSaveable { mutableIntStateOf(24) }
    Sheet("显示与排序", close, {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            PantryLink("恢复默认", Pantry.jade) { stored = columns.defaults.encode() }
            PantryButton("完成", Modifier.weight(1f), primary = true) { save(draft) }
        }
    }) {
        SettingLabel("选择要显示的分栏", "三餐共用，至少保留一栏。隐藏分栏后，仍能搜到里面的标签。")
        order.take(limit).forEachIndexed { index, tab ->
            val on = tab.id !in draft.hidden
            PantryRule()
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f).heightIn(min = 60.dp)
                    .toggleable(on, enabled = !on || visible > 1, role = Role.Checkbox) {
                        stored = draft.toggle(tab.id).encode()
                    }.padding(vertical = 6.dp, horizontal = 2.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    Box(Modifier.size(22.dp).background(if (on) Pantry.jade else Pantry.paper, CircleShape)
                        .border(1.dp, if (on) Pantry.jade else Pantry.hint, CircleShape), contentAlignment = Alignment.Center) {
                        if (on) Mark(Symbol.Check, Pantry.gilt, 17.dp)
                    }
                    Text(tab.label, Modifier.weight(1f), style = ink(16, if (on) Pantry.ink else Pantry.hint))
                }
                if (index > 0) PantryLink("上移", Pantry.jade) {
                    stored = draft.move(tab.id, -1, columns.all.keys).encode()
                } else Spacer(Modifier.width(48.dp))
                if (index < order.lastIndex) PantryLink("下移", Pantry.jade) {
                    stored = draft.move(tab.id, 1, columns.all.keys).encode()
                    if (index == limit - 1) limit += 24
                } else Spacer(Modifier.width(48.dp))
            }
        }
        if (order.size > limit) PantryLink("继续查看 · 还剩 ${order.size - limit} 栏") { limit += 24 }
    }
}
