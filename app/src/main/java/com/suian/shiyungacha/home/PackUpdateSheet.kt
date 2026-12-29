package com.suian.shiyungacha

import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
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
    val affected = remember(diff, book.menus) {
        val ids = diff.effective.mapNotNullTo(hashSetOf(), ::foodIdAt)
        book.menus.filter { menu -> menu.dishes.any { it.foodId in ids } }
    }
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
        Note("只保留当前版供下次回退。个人改名、分类和搭配不随包更改。")
        PantryRule()
        Text("新增 ${diff.added.size} · 变动 ${diff.changed.size} · 移除 ${diff.removed.size}",
            Modifier.padding(top = 9.dp), style = ink(17, Pantry.ink))
        Note("清单另计。实际切换 ${diff.effective.size} 个文件。")
        if (affected.isNotEmpty()) {
            Text("涉及菜单：" + affected.joinToString("、") { it.meal.title + " · " + it.name },
                style = ink(16, Pantry.seal))
            Note("未改过的菜名会跟随更新。分类建议有变化时，可在资源包列表逐项查看。")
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
internal fun PackCategorySheet(
    home: HomeControl, changes: List<CategoryChange>, adjust: (MealMenu) -> Unit, close: () -> Unit,
) {
    var result by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf(false) }
    fun choose(change: CategoryChange, sync: Boolean): Boolean {
        error = !home.resolveCategory(change, sync)
        result = if (error) "尚未保存，请重试"
            else (if (sync) "已同步" else "已保留") + " · " + change.menu.name + " · " + change.dish.name
        return !error
    }
    Sheet("分类变化", close, {
        result?.let { label ->
            Text(label, Modifier.padding(bottom = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                style = ink(15, if (error) Pantry.seal else Pantry.jade),
                maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
        PantryButton(if (changes.isEmpty()) "完成" else "稍后再看", Modifier.fillMaxWidth(), action = close)
    }) {
        if (changes.isEmpty()) Note("这次的分类建议已处理。")
        else Note("逐道决定。同步只改这道菜的归类，不删除分类，也不调整搭配份数。")
        var limit by rememberSaveable { mutableIntStateOf(12) }
        for (rows in changes.take(limit).groupBy { it.menu.id }.values) {
            val menu = rows.first().menu
            Text(menu.meal.title + " · " + menu.name,
                Modifier.padding(vertical = 9.dp).semantics { heading() }, style = ink(19, Pantry.jade))
            if (menu.id in home.book.drafts) Note("只处理已保存的菜单，未完成的编辑仍保留在草稿中。")
            val names = menu.categories.associate { it.id to it.name }
            for (row in rows) {
                PantryRule()
                Text(row.dish.name, Modifier.padding(top = 8.dp), style = ink(18, Pantry.ink))
                row.dish.foodId?.let { Note(it) }
                Note("包内建议：${row.before.labels()} → ${row.after.labels()}")
                Text("你的分类：${row.current.labels()} → ${row.proposed.labels()}",
                    color = Pantry.ink, fontSize = 16.sp)
                val new = row.proposed - names.values.toSet() - UNGROUPED
                if (new.isNotEmpty()) Note("同步将新建：" + new.labels())
                for (plan in row.plans) {
                    Text("影响「${plan.name}」：" + plan.counts.entries.joinToString("、") {
                        names[it.key] + " × " + it.value
                    }, Modifier.padding(top = 5.dp), color = Pantry.seal, fontSize = 15.sp)
                }
                Row(Modifier.padding(vertical = 7.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    PantryButton("保留原样", Modifier.weight(1f)) { choose(row, false) }
                    PantryButton("同步此菜", Modifier.weight(1f)) { choose(row, true) }
                }
                if (row.plans.isNotEmpty()) {
                    PantryLink("同步并调整搭配", Pantry.jade) { if (choose(row, true)) adjust(menu) }
                }
            }
        }
        if (changes.size > limit) PantryLink("继续查看 · 还剩 ${changes.size - limit} 项") { limit += 12 }
    }
}
