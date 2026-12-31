package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** 编辑页和管理页搜索都不抢走菜名的输入焦点。 */
@Composable
internal fun TagSearch(hint: String, value: String, change: (String) -> Unit) {
    val focus = LocalFocusManager.current
    PickerSearch(value, { change(it.singleLineName()) }, { focus.clearFocus() }, Modifier.fillMaxWidth(), hint)
}

@Composable
private fun TagChip(text: String, selected: Boolean, pick: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).toggleable(selected, role = Role.Checkbox) { pick() },
        contentAlignment = Alignment.Center) {
        Text(if (selected) "✓ $text" else text,
            Modifier.background(if (selected) Pantry.jade else Pantry.soft, RoundedCornerShape(8.dp))
                .padding(horizontal = 9.dp, vertical = 7.dp),
            color = if (selected) Pantry.gilt else Pantry.hint, fontSize = 14.sp)
    }
}

@OptIn(ExperimentalLayoutApi::class, ExperimentalFoundationApi::class)
@Composable
internal fun DishTagFields(draft: EditBasket, change: (EditBasket) -> Unit, manage: () -> Unit) {
    val menu = draft.menu
    val groups = remember(menu) { menu.editorGroups() }
    val picked = remember(draft) { menu.tagsOf(draft.inputDish()) }
    var open by rememberSaveable(menu.id, draft.editingId) { mutableStateOf<String?>(null) }
    var adding by rememberSaveable { mutableStateOf(false) }
    for (group in groups.filter { it.enabled }) key(group.id) {
        val expanded = open == group.id
        val toggle = { open = if (expanded) null else group.id }
        val requester = remember { BringIntoViewRequester() }
        val action = (if (expanded) "收起" else "展开") + group.name
        var problem by remember(draft) { mutableStateOf<String?>(null) }
        val choose: (String) -> Unit = { id ->
            val next = draft.toggleDishTag(group.id, id) { problem = it }
            if (next !== draft) change(next)
        }
        PantryRule()
        Row(Modifier.fillMaxWidth().heightIn(min = 55.dp).bringIntoViewRequester(requester),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
            Text(group.name, Modifier.widthIn(min = 42.dp, max = if (expanded) 150.dp else 70.dp)
                .clickable(role = Role.Button, onClickLabel = action, onClick = toggle)
                .padding(vertical = 12.dp), maxLines = if (expanded) 3 else 2,
                overflow = TextOverflow.Ellipsis, style = ink(15, Pantry.ink))
            if (expanded) {
                Text(if (group.single) "单选" else "可多选", Modifier.weight(1f), color = Pantry.hint, fontSize = 14.sp)
            } else {
                // 折叠时保留已选项，候选只取本菜单的常用值。不同餐段的其他类别可在展开后加入。
                val local = if (group.id == PickerAxis.GROUP.id)
                    menu.categories.associate { it.id to it.name } else group.tags
                val selected = local.keys.filter { it in picked && it != UNGROUPED }
                val keys = selected + (local.keys - picked - UNGROUPED).take((3 - selected.size).coerceAtLeast(0))
                FlowRow(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    for (id in keys) TagChip(local.getValue(id), id in picked) { choose(id) }
                    if (keys.isEmpty()) PantryLink("＋ 添加标签", Pantry.jade, toggle)
                }
            }
            Box(Modifier.size(48.dp).clickable(role = Role.Button, onClick = toggle)
                .semantics { contentDescription = action }, contentAlignment = Alignment.Center) {
                Box(Modifier.rotate(if (expanded) 180f else 0f)) { Mark(Symbol.Down, Pantry.hint, 17.dp) }
            }
        }
        if (expanded) {
            LaunchedEffect(group.id) { requester.bringIntoView() }
            var query by rememberSaveable { mutableStateOf("") }
            val term = query.trim()
            TagSearch("搜索${group.name}，或新建标签", query) { query = it }
            val options = group.tags.filterValues { it.contains(term, ignoreCase = true) }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                options.forEach { (id, name) ->
                    val extra = group.id == PickerAxis.GROUP.id && id != UNGROUPED && menu.categories.none { it.id == id }
                    TagChip(if (extra) "＋$name" else name, id in picked) { choose(id) }
                }
            }
            if (tagName(term, group.tags.values) != null) {
                PantryLink("＋ 新建并选中「$term」", Pantry.jade) {
                    draft.addDishTag(group.id, term) { problem = it }?.let { change(it); query = "" }
                }
            } else if (term.isNotEmpty() && options.isEmpty()) PantryError("请换个标签名，最多 128 字")
            Spacer(Modifier.height(6.dp))
        }
        problem?.let { PantryError(it) }
    }
    PantryRule()
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
        PantryLink("＋ 添加标签组", Pantry.jade) { adding = true }
        PantryLink("管理标签", Pantry.jade, manage)
    }
    if (adding) {
        var query by rememberSaveable { mutableStateOf("") }
        val term = query.trim()
        val close = { adding = false }
        Sheet("添加标签组", close, {
            PantryButton("新建标签组", Modifier.fillMaxWidth(), primary = true,
                enabled = tagName(term, groups.map { it.name }) != null) {
                draft.addDishGroup(term)?.let {
                    change(it)
                    open = it.menu.facets.last().id
                    close()
                }
            }
        }) {
            TagSearch("搜索标签组，或输入新组名", query) { query = it }
            val matches = groups.filter { it.name.contains(term, ignoreCase = true) }
            if (term.isNotEmpty() && matches.isEmpty() && tagName(term, emptyList()) == null)
                PantryError("请换个组名，最多 128 字")
            for (group in matches.sortedBy { it.enabled }) {
                Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clickable(role = Role.Button) {
                    if (!group.enabled) change(draft.enableDishGroup(group.id))
                    open = group.id
                    close()
                }, verticalAlignment = Alignment.CenterVertically) {
                    Text(group.name, Modifier.weight(1f), style = ink(16, Pantry.ink))
                    Text(if (group.enabled) "展开" else "添加到本菜单", color = Pantry.jade, fontSize = 15.sp)
                }
                PantryRule()
            }
        }
    }
}
