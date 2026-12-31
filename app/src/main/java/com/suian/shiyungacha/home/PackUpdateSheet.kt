package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
private fun Note(text: String) {
    Text(text, Modifier.padding(vertical = 3.dp), color = Pantry.hint, fontSize = 15.sp, lineHeight = 21.sp)
}

private fun Set<String>.labels() = joinToString("、").ifEmpty { UNGROUPED }

/** 导入和回退用同一份对照。排序在两种情况下都不可改，未确认前仍用原索引。 */
@Composable
internal fun PackCompareSheet(book: FamilyLobby, review: PackReview, close: () -> Unit, confirm: () -> Unit) {
    val diff = requireNotNull(review.comparison)
    val incoming = review.pack
    val base = review.base
    val id = incoming.manifest.id
    val rank = base.order.enabled.indexOf(id)
    val action = if (review.rollback) "回退" else "替换"
    var detail by rememberSaveable(review) { mutableStateOf<Boolean?>(null) }
    if (detail != null) {
        val back = { detail = null }
        val old = detail == true
        val pack = if (old) diff.old else incoming
        Sheet(if (old) "当前版内容" else "$action 后的内容", back, {
            PantryButton("返回对比", Modifier.fillMaxWidth(), action = back)
        }) {
            PackTitle(pack)
            PackContents(if (old) base else diff.next, pack)
        }
        return
    }
    val paths = remember(diff) { (diff.added + diff.removed + diff.changed + diff.effective)
        .sortedWith(compareBy({ it !in diff.effective }, { it })) }
    val affected = remember(diff, book.menus, book.archive) { diff.affectedMenus(base, book) }
    Sheet(if (review.rollback) "回退上一版？" else "替换资源包？", close, {
        SheetActions(close, "确认$action", confirm = confirm)
    }) {
        Text(id, style = ink(16, Pantry.jade))
        for ((label, pack) in listOf("当前" to diff.old, "将用" to incoming)) {
            PantryRule()
            Text("$label · ${pack.manifest.name}  ${pack.manifest.version}",
                Modifier.padding(top = 8.dp), style = ink(18, Pantry.ink))
            Note("作者：" + pack.manifest.authors.joinToString("、"))
        }
        if (!review.rollback) Note("包 ID 和作者名都可以填写，请核实文件来源。")
        Text(if (rank < 0) "继续停用，不影响当前菜品库" else "保持启用 · 第 ${rank + 1} 位",
            Modifier.padding(vertical = 6.dp), style = ink(16, Pantry.jade))
        Note("只保留当前版供下次回退。模型和签面随包切换，菜单和搭配不自动改动。")
        PantryRule()
        Text("新增 ${diff.added.size} · 变动 ${diff.changed.size} · 移除 ${diff.removed.size}",
            Modifier.padding(top = 9.dp), style = ink(17, Pantry.ink))
        Note("清单另计。实际切换 ${diff.effective.size} 个文件。")
        if (affected.isNotEmpty()) {
            Text("涉及菜单：" + affected.joinToString("、") { it.meal.title + " · " + it.name },
                style = ink(16, Pantry.seal))
            Note("采用的预设有变化时，可在「餐品更新」逐项确认菜名、类别和标签。")
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PantryLink("查看当前版", Pantry.jade) { detail = true }
            PantryLink("查看" + action + "后", Pantry.jade) { detail = false }
        }
        var limit by rememberSaveable(review) { mutableIntStateOf(12) }
        for (path in paths.take(limit)) {
            val kind = when (path) {
                in diff.added -> "新增"
                in diff.removed -> "移除"
                in diff.changed -> "变动"
                else -> "关联变动"
            }
            val food = foodIdAt(path)?.takeIf { path.endsWith("/food.json") }
            val old = diff.old.foods[food]
            val next = incoming.foods[food]
            PantryRule()
            Text("$kind · " + (next?.name ?: old?.name ?: path.substringAfterLast('/')),
                Modifier.padding(top = 8.dp), style = ink(16, Pantry.ink))
            if (old != null && next != null) {
                if (old.name != next.name) Note("菜名：${old.name} → ${next.name}")
                if (old.recommended != next.recommended)
                    Note("建议：${old.recommended.labels()} → ${next.recommended.labels()}")
            }
            Note(path)
            if (path.startsWith("assets/")) {
                val winner = diff.next.provider(path)
                val result = when {
                    rank < 0 -> "保持停用"
                    path !in diff.effective -> "生效内容不变"
                    winner == null -> "不再提供"
                    winner === incoming -> "随包生效"
                    else -> "改由 " + winner.manifest.label + " 提供"
                }
                Text(result, Modifier.padding(bottom = 7.dp), color = Pantry.jade, fontSize = 15.sp)
            }
        }
        if (limit < paths.size) PantryLink("继续查看 · 还剩 ${paths.size - limit} 项") { limit += 12 }
    }
}

@Composable
internal fun DishUpdates(home: HomeControl, library: PackLibrary, close: () -> Unit) {
    val changes = remember(library, home.book.menus, home.book.archive) { home.book.dishUpdates(library) }
    DishUpdateSheet(home, changes, null, close)
}

@Composable
internal fun DishUpdateSheet(
    home: HomeControl, changes: List<DishUpdate>, adjust: ((MealMenu) -> Unit)?, close: () -> Unit,
) {
    var result by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf(false) }
    fun choose(change: DishUpdate, selected: Set<String>): MealMenu? {
        val book = home.book
        val next = book.resolveDishUpdate(change, selected)
        error = next === book || !home.commitBook(next)
        result = if (error) "尚未保存，请重新查看后再试"
            else (if (selected.isEmpty()) "已保留" else "已更新") + " · " + change.menu.name + " · " + change.dish.name
        return if (error) null else home.book.menus.find { it.id == change.menu.id }
    }
    Sheet("餐品更新", close, {
        result?.let { label ->
            Text(label, Modifier.padding(bottom = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                style = ink(15, if (error) Pantry.seal else Pantry.jade),
                maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
        if (changes.isEmpty()) PantryButton("完成", Modifier.fillMaxWidth(), action = close)
        else Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
            PantryLink("稍后再看", Pantry.hint, close)
        }
    }, tally = if (changes.isEmpty()) null else "${changes.size} 道") {
        if (changes.isEmpty()) {
            Column(Modifier.fillMaxWidth().padding(vertical = 28.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                Text("暂无待确认的更新", style = ink(20, Pantry.jade))
                Text("采用的餐品预设有变化时，会显示在这里。", Modifier.padding(top = 8.dp),
                    color = Pantry.hint, fontSize = 15.sp, lineHeight = 22.sp, textAlign = TextAlign.Center)
            }
        } else Note("勾选要采用的建议。确认后，其余项保留原样，本次不再提醒。")
        var limit by rememberSaveable { mutableIntStateOf(12) }
        for (rows in changes.take(limit).groupBy { it.menu.id }.values) {
            val menu = rows.first().menu
            Text(menu.meal.title + " · " + menu.name,
                Modifier.padding(top = 12.dp, bottom = 3.dp).semantics { heading() },
                color = Pantry.jade, fontSize = 15.sp, lineHeight = 21.sp)
            if (menu.id in home.book.drafts) Note("草稿里改过的内容会保留。")
            for (row in rows) key(menu.id, row.dish.id) {
                Column(Modifier.fillMaxWidth().padding(vertical = 6.dp)
                    .background(Pantry.paper, RoundedCornerShape(18.dp)).padding(14.dp)) {
                    DishUpdateRow(row, adjust) { choose(row, it) }
                }
            }
        }
        if (changes.size > limit) PantryLink("继续查看 · 还剩 ${changes.size - limit} 道") { limit += 12 }
    }
}

@Composable
private fun DishUpdateRow(row: DishUpdate, adjust: ((MealMenu) -> Unit)?, choose: (Set<String>) -> MealMenu?) {
    var selected by rememberSaveable(row.fields) { mutableStateOf<Set<String>>(row.defaults) }
    val facets = remember(row.menu) { row.menu.tagFacets().associateBy { it.id } }
    val source = requireNotNull(row.dish.adoption?.source)
    val pack = row.library.source(source)?.manifest?.name ?: source
    Text(row.dish.name, Modifier.semantics { heading() }, style = ink(23, Pantry.jade))
    Text("预设：$pack · " + row.values.getValue("name").single(),
        Modifier.padding(top = 3.dp, bottom = 6.dp), color = Pantry.hint, fontSize = 14.sp, lineHeight = 20.sp)
    for (field in row.fields) {
        val id = field.key
        val facet = facets[id]
        val label = if (id == "name") "菜名" else facet?.name ?: id
        val checked = id in selected
        val enabled = field.blocked == null
        fun display(values: Set<String>): String {
            if (id == PickerAxis.GROUP.id || id == "name") return values.labels()
            return values.joinToString("、") { tag ->
                facet?.tags?.get(tag) ?: row.library.labels.options[id]?.find { it.id == tag }?.name ?: tag
            }.ifEmpty { "无标签" }
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 4.dp)
            .background(if (checked) Pantry.jade.copy(alpha = .065f) else Pantry.soft, RoundedCornerShape(11.dp))
            .toggleable(checked, enabled = enabled, role = Role.Checkbox) {
                selected = if (it) selected + id else selected - id
            }.padding(10.dp)) {
            Checkbox(checked, null, Modifier.padding(end = 9.dp), enabled = enabled,
                colors = CheckboxDefaults.colors(checkedColor = Pantry.jade, uncheckedColor = Pantry.hint,
                    checkmarkColor = Pantry.gilt))
            Column(Modifier.weight(1f)) {
                Row(Modifier.fillMaxWidth().padding(bottom = 4.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Text(label + if (field.personal) " · 自定义" else "", Modifier.weight(1f),
                        style = ink(16, Pantry.ink))
                    Text(if (checked) "采用建议" else "保留当前", Modifier.padding(start = 6.dp),
                        color = if (checked) Pantry.jade else Pantry.hint, fontSize = 14.sp)
                }
                val chosen = if (checked) field.after else field.current
                for ((caption, values) in listOf("当前" to field.current, "建议" to field.after)) {
                    Row(Modifier.fillMaxWidth()) {
                        Text(caption, Modifier.padding(end = 10.dp),
                            color = Pantry.hint, fontSize = 14.sp, lineHeight = 22.sp)
                        Text(display(values), Modifier.weight(1f), color = if (values == chosen) Pantry.jade else Pantry.hint,
                            fontSize = 16.sp, lineHeight = 22.sp)
                    }
                }
                field.blocked?.let { Text(it, color = Pantry.seal, fontSize = 15.sp) }
            }
        }
    }
    val category = PickerAxis.GROUP.id
    if (category in selected) {
        val added = row.values[category].orEmpty() - row.menu.categories.map { it.name }.toSet()
        if (added.isNotEmpty()) Note("将加入菜单类别：" + added.labels())
    }
    val affected = row.affectedPlans(selected)
    if (affected.isNotEmpty()) Text("可能影响搭配：" + affected.joinToString("、") { it.name },
        Modifier.padding(top = 5.dp), color = Pantry.seal, fontSize = 15.sp)
    Row(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(14.dp),
        verticalAlignment = Alignment.CenterVertically) {
        PantryLink("保留原样", Pantry.hint) { choose(emptySet()) }
        PantryButton("更新所选", Modifier.weight(1f), primary = true, enabled = selected.isNotEmpty()) {
            choose(selected)
        }
    }
    if (affected.isNotEmpty() && adjust != null) {
        PantryLink("更新并调整搭配", Pantry.jade) { choose(selected)?.let(adjust) }
    }
}
