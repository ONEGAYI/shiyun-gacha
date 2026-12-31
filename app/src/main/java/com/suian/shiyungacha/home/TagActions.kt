package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun TagNameSheet(title: String, initial: String, dismiss: () -> Unit, submit: (String) -> String) {
    var input by rememberSaveable { mutableStateOf(initial) }
    var error by remember { mutableStateOf("") }
    fun accept() {
        error = if (tagName(input, emptyList()) == null) "请填写有效名称，最多 128 字" else submit(input)
    }
    Sheet(title, dismiss, {
        SheetActions(dismiss, "确定", confirm = ::accept)
    }) {
        PantryField(title, input, "填写名称", { input = it; error = "" }, ::accept)
        if (error.isNotEmpty()) PantryError(error)
        Text(if (initial.isEmpty()) "其他菜单也可以选用。" else "所有菜单和草稿会一起改名，食记保持原样。",
            Modifier.padding(vertical = 8.dp), color = Pantry.hint, fontSize = 15.sp)
    }
}

@Composable
private fun TagConfirm(
    title: String, dismiss: () -> Unit, label: String, enabled: Boolean = true,
    submit: () -> Boolean, content: @Composable ColumnScope.() -> Unit,
) {
    var failed by remember { mutableStateOf(false) }
    Sheet(title, dismiss, {
        if (failed) PantryError("没有保存成功，请核对后重试")
        SheetActions(dismiss, label, enabled) {
            if (submit()) dismiss() else failed = true
        }
    }, body = content)
}

private fun MealMenu.caption() = "${meal.title} · $name"

@Composable
private fun TagNote(text: String) {
    Text(text, Modifier.padding(vertical = 6.dp), color = Pantry.hint, fontSize = 15.sp, lineHeight = 22.sp)
}

@Composable
internal fun TagResetSheet(needed: Boolean, dismiss: () -> Unit, reset: () -> Boolean) {
    if (!needed) {
        Sheet("重置预设", dismiss, {
            PantryButton("知道了", Modifier.fillMaxWidth(), primary = true, action = dismiss)
        }) { TagNote("自带的标签组和标签都在，无需补回。") }
        return
    }
    TagConfirm("补回缺少的预设？", dismiss, "确认重置", submit = reset) {
        Text("补回「类别」「口味」「做法」「食材」中缺少的组和标签。", style = ink(17, Pantry.ink))
        TagNote("保留已有的改名和自建内容，不会重新给菜打标签。")
    }
}

/** 同一菜的多份草稿与保存版只在内容有差异时分行。 */
@Composable
internal fun TagUsage(catalog: TagCatalog, group: DishFacet, tag: String? = null) {
    val refs = remember(catalog, group, tag) { catalog.references(group.id, tag) }
    if (refs.isNotEmpty()) {
        Text("搭配 · ${refs.size} 处", Modifier.padding(top = 12.dp), style = ink(17, Pantry.ink))
        refs.forEach { TagNote(it) }
    }
    val found = remember(catalog, group, tag) {
        catalog.dishes.filter { row ->
            if (tag != null) tag in row.ids else row.labels(group).isNotEmpty()
        }.distinctBy { Triple(it.key, it.name, it.commonLabels(group) to it.variantLabels(group, tag)) }
            .groupBy { it.key.first }
    }
    Text(if (found.isEmpty()) "暂未使用" else "使用中的菜 · ${found.size} 套菜单",
        Modifier.padding(top = 16.dp, bottom = 8.dp), style = ink(17, Pantry.ink))
    if (found.isEmpty()) TagNote("还没有菜用到这个标签" + if (tag == null) "组" else "")
    for (menu in catalog.menus) {
        val rows = found[menu.id] ?: continue
        var limit by remember(menu.id, group.id, tag) { mutableIntStateOf(24) }
        Column(Modifier.fillMaxWidth().padding(bottom = 10.dp)
            .background(Pantry.paper, RoundedCornerShape(13.dp))
            .border(1.dp, Pantry.edge, RoundedCornerShape(13.dp)).padding(horizontal = 14.dp)) {
            Text(if (menu.name == "${menu.meal.title}菜单") menu.name else menu.caption(),
                Modifier.padding(vertical = 10.dp), color = Pantry.jade,
                fontSize = 15.sp, fontWeight = FontWeight.Bold)
            rows.take(limit).forEach { row ->
                val variants = row.variantLabels(group, tag)
                PantryRule()
                Row(Modifier.fillMaxWidth().heightIn(min = 48.dp).padding(vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Column(Modifier.weight(1f)) {
                        Text(row.name, fontSize = 16.sp, color = Pantry.ink)
                        if (row.source != "已保存") Text(row.source, fontSize = 13.sp, color = Pantry.hint)
                        if (variants.isNotEmpty()) {
                            val common = if (tag == null) row.commonLabels(group)
                                else if (tag in row.common) setOf(group.tags.getValue(tag)) else emptySet()
                            if (common.isNotEmpty()) Text("公共 · " + common.joinToString("、"),
                                fontSize = 14.sp, color = Pantry.hint)
                            variants.forEach { Text(it, fontSize = 14.sp, color = Pantry.hint) }
                        }
                    }
                    if (tag == null && variants.isEmpty()) Text(row.labels(group).joinToString("、"),
                        Modifier.weight(1f, fill = false), fontSize = 14.sp, color = Pantry.hint)
                }
            }
            if (rows.size > limit) PantryLink("展开剩余 ${rows.size - limit} 项", Pantry.jade) { limit += 24 }
        }
    }
}

@Composable
internal fun TagSingleSheet(
    catalog: TagCatalog, group: DishFacet, dismiss: () -> Unit, save: (FamilyLobby?) -> Boolean,
) {
    val conflicts = remember(catalog, group) { catalog.conflicts(group) }
    val problems = remember(conflicts, group) { conflicts.mapNotNull { it.singleProblem(group) }.distinct() }
    TagConfirm("改为单选", dismiss, "确认改为单选", enabled = problems.isEmpty(), submit = {
        save(catalog.selection(group.id, true, resolve = true))
    }) {
        Text("每份菜的公共标签和所选规格合计最多选 1 个「${group.name}」标签。", style = ink(17, Pantry.ink))
        if (problems.isNotEmpty()) problems.forEach { PantryError(it) }
        else if (conflicts.isEmpty()) TagNote("当前各菜单和草稿都没有冲突。")
        else {
            TagNote("按标签顺序只保留排在最前的一项。想保留别的，可以先调整标签排序。")
            for (menu in catalog.menus) {
                val rows = conflicts.filter { it.key.first == menu.id }
                if (rows.isEmpty()) continue
                PantryRule()
                Text(menu.caption(), Modifier.padding(top = 8.dp), style = ink(16, Pantry.jade))
                rows.forEach { row ->
                    val kept = group.tags.entries.first { it.key in row.common }.value
                    TagNote("${row.name} · ${row.source} → 保留「$kept」")
                }
            }
        }
        val uses = catalog.references(group.id)
        if (uses.isNotEmpty()) PantryError("这些搭配可能配不齐：" + uses.joinToString("、"))
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun TagRemoveSheet(
    catalog: TagCatalog, group: DishFacet, tag: String?, replacing: Boolean,
    dismiss: () -> Unit, save: (FamilyLobby?) -> Boolean,
) {
    val label = if (tag == null) group.name else group.tags.getValue(tag)
    val uses = remember(catalog, group, tag) { catalog.references(group.id, tag) }
    var query by rememberSaveable { mutableStateOf("") }
    var target by rememberSaveable { mutableStateOf<String?>(null) }
    var keep by rememberSaveable { mutableStateOf(replacing) }
    val action = when {
        !replacing -> if (tag == null) "删除标签组" else "删除标签"
        keep -> "替换菜品标签"
        else -> "合并标签"
    }
    val ready = (keep || uses.isEmpty()) && (!replacing || target in group.tags)
    val preview = remember(catalog, group, tag, target, keep, ready) {
        if (ready) catalog.previewRemoval(group.id, tag, target, keep) else null
    }
    TagConfirm(action, dismiss, "确认$action", enabled = preview?.book != null, submit = {
        save(preview?.book)
    }) {
        Text("「$label」", style = ink(18, Pantry.ink))
        if (replacing) {
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                PantryTag("替换，保留旧标签", keep) { keep = true }
                PantryTag("合并，删除旧标签", !keep) { keep = false }
            }
            TagSearch("搜索目标标签", query) { query = it }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for ((id, name) in group.tags) if (id != tag && name.contains(query.trim(), true))
                    PantryTag(name, target == id) { target = id }
            }
            val dest = group.tags[target]
            TagNote(if (dest == null) "请选择同组的目标标签。" else "各菜单和草稿中的「$label」都将换成「$dest」。")
        } else {
            TagNote(if (tag == null) "所有菜单和草稿都会移除这组标签，菜品仍保留。"
                else "从所有菜单和草稿移除这个标签，菜品仍保留。")
            TagNote("误删可立即撤销。待选餐和过去的食记不变。")
        }
        if (replacing) TagNote("待选餐和过去的食记不变。")
        if (uses.isNotEmpty()) PantryError(if (keep) "原搭配仍引用旧标签，替换后可能配不齐。"
            else "请先到「这餐怎么搭」调整下列搭配，再回来操作。")
        preview?.problem?.let { PantryError(it) }
        if (ready && preview == null) PantryError("无法使用这个目标标签，请检查其他菜单里是否有同名类别。")
        TagUsage(catalog, group, tag)
    }
}

@Composable
internal fun TagBatchSheet(
    catalog: TagCatalog, group: DishFacet, tag: String, dismiss: () -> Unit, save: (FamilyLobby?) -> Boolean,
) {
    val name = group.tags.getValue(tag)
    var add by rememberSaveable { mutableStateOf(true) }
    var query by rememberSaveable { mutableStateOf("") }
    var selected by remember(add) { mutableStateOf(emptySet<Pair<String, String>>()) }
    var limit by remember(add, query) { mutableIntStateOf(32) }
    val menus = catalog.menus.associateBy { it.id }
    val rows = remember(add, catalog, tag) {
        catalog.dishes.filter { it.key.second.isNotEmpty() && (tag in it.common) != add }.groupBy { it.key }
    }
    val visible = rows.filter { (key, copies) ->
        val term = query.trim()
        menus.getValue(key.first).caption().contains(term, true) || copies.any { it.name.contains(term, true) }
    }
    val verb = if (add) "添加" else "移除"
    val problem = remember(catalog, group, tag, selected, add) { catalog.batchProblem(group, tag, selected, add) }
    TagConfirm("批量标注", dismiss, "$verb · ${selected.size} 道", selected.isNotEmpty() && problem == null, {
        save(catalog.batch(group.id, tag, selected, add))
    }) {
        Text("${group.name} · $name", style = ink(17, Pantry.ink))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PantryTag("添加标签", add) { add = true }
            PantryTag("移除标签", !add) { add = false }
        }
        TagNote("只改菜品和对应草稿的公共标签，不改各行规格。" + if (add && group.single) "同组原标签将被替换。" else "")
        problem?.let { PantryError(it) }
        TagSearch("搜索菜名或菜单", query) { query = it }
        if (visible.isEmpty()) TagNote("没有可以$verb「$name」的菜")
        else Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PantryLink("全选结果 · ${visible.size}", Pantry.jade) { selected = selected + visible.keys }
            if (selected.isNotEmpty()) PantryLink("清空选择", Pantry.hint) { selected = emptySet() }
        }
        for ((key, copies) in visible.entries.take(limit)) {
            val on = key in selected
            PantryRule()
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp)
                .toggleable(on, role = Role.Checkbox) { selected = if (it) selected + key else selected - key }
                .padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(Modifier.size(22.dp).border(1.dp, Pantry.jade, CircleShape)
                    .background(if (on) Pantry.jade else Pantry.paper, CircleShape), contentAlignment = Alignment.Center) {
                    if (on) Text("✓", color = Pantry.gilt, fontSize = 15.sp)
                }
                Column(Modifier.weight(1f)) {
                    Text(copies.map { it.name }.distinct().joinToString(" / "), style = ink(16, Pantry.ink))
                    Text(menus.getValue(key.first).caption() + " · " + copies.joinToString("、") { it.source },
                        color = Pantry.hint, fontSize = 14.sp)
                }
            }
        }
        if (visible.size > limit) PantryLink("继续查看 · 还剩 ${visible.size - limit} 道", Pantry.jade) { limit += 32 }
    }
}
