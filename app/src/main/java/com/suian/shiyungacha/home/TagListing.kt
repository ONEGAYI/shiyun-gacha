package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

internal data class TagSection(val title: String, val ids: List<String>)

/** 分类在本菜单里可以只用一部分；排序修改全局顺序，必须展示未经筛选的全表。 */
internal fun List<DishFacet>.tagSections(
    menu: MealMenu?, group: DishFacet?, query: String, sorting: Boolean,
): List<TagSection> {
    val term = query.trim()
    val title = if (group == null) "标签组" else "标签"
    val keys = if (group == null) {
        filter { sorting || it.name.contains(term, true) || it.tags.values.any { name -> name.contains(term, true) } }
            .map { it.id }
    } else group.tags.filterValues { sorting || it.contains(term, true) }.keys.toList()
    if (keys.isEmpty()) return emptyList()
    if (sorting || menu == null || group?.id != PickerAxis.GROUP.id) return listOf(TagSection(title, keys))
    val here = menu.categories.mapTo(hashSetOf()) { it.id }
    val (used, other) = keys.partition { it in here }
    return listOf(TagSection("本菜单", used), TagSection("其他菜单", other)).filter { it.ids.isNotEmpty() }
}

@Composable
internal fun TagListing(
    catalog: TagCatalog, menu: MealMenu?, group: DishFacet?, sorting: Boolean, sort: () -> Unit,
    save: (FamilyLobby?) -> Boolean, go: (String?, String?) -> Unit,
) {
    var query by rememberSaveable { mutableStateOf("") }
    val term = if (sorting) "" else query.trim()
    var limit by rememberSaveable(sorting, term) { mutableIntStateOf(32) }
    val groups = remember(catalog) { catalog.groups.associateBy { it.id } }
    val local = remember(menu) { menu?.tagFacets()?.associateBy { it.id }.orEmpty() }
    val sections = remember(menu, group, groups, term, sorting) {
        catalog.groups.tagSections(menu, group, term, sorting)
    }
    val labels = group?.tags ?: groups.mapValues { it.value.name }
    if (labels.isEmpty()) {
        Text(if (group == null) "还没有标签组" else "还没有标签",
            Modifier.padding(top = 28.dp), style = ink(18, Pantry.ink))
        Text(if (group == null) "可以新建一组，也可以用「重置预设」补回内置组。" else "点下方「新建标签」添加第一个标签。",
            Modifier.padding(top = 8.dp), fontSize = 15.sp, color = Pantry.hint)
        return
    }
    if (!sorting) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Box(Modifier.weight(1f)) {
                TagSearch(if (group == null) "搜索标签组或标签" else "搜索标签", query) { query = it }
            }
            if (labels.size > 1) PantryLink("排序", Pantry.jade, sort)
        }
    }
    if (sections.isEmpty()) Text("没有找到「$term」", Modifier.padding(vertical = 20.dp),
        fontSize = 16.sp, color = Pantry.hint)
    var shown = 0
    for (section in sections) {
        if (shown >= limit) break
        val caption = when {
            sorting -> "调整${section.title}顺序"
            group == null -> "标签组"
            section.title == "本菜单" -> menu?.name ?: section.title
            else -> section.title
        }
        Row(Modifier.padding(top = 18.dp, bottom = 8.dp).fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically) {
            Text(caption, Modifier.weight(1f, fill = false).semantics { heading() }, maxLines = 1,
                overflow = TextOverflow.Ellipsis, color = Pantry.hint, fontSize = 14.sp, fontWeight = FontWeight.Medium)
            Text("  ·  ${section.ids.size}", color = Pantry.hint, fontSize = 14.sp)
        }
        val shape = RoundedCornerShape(14.dp)
        Column(Modifier.fillMaxWidth().clip(shape).background(Pantry.paper)) {
            for ((index, id) in section.ids.take(limit - shown).withIndex()) {
                if (index != 0) Box(Modifier.padding(start = 15.dp)) { PantryRule() }
                val name = labels.getValue(id)
                val info = if (group == null) {
                    val options = groups.getValue(id)
                    val matches = if (term.isBlank()) emptyList() else options.tags.values.filter { it.contains(term, true) }
                    if (matches.isNotEmpty()) matches.joinToString("、")
                    else listOf(if (options.single) "单选" else "多选", when {
                        local[id]?.enabled != true -> "本菜单未启用"
                        local[id]?.draw == true -> "可按标签搭配"
                        else -> "本菜单已启用"
                    }).joinToString(" · ")
                } else null
                Row(Modifier.fillMaxWidth().heightIn(min = if (group == null) 68.dp else 54.dp)
                    .clickable(enabled = !sorting, role = Role.Button) {
                        if (group == null) go(id, null) else go(group.id, id)
                    }.padding(horizontal = 15.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f).padding(vertical = 9.dp)) {
                        if (group == null) Text(name, style = ink(18, Pantry.ink))
                        else Text(name, color = Pantry.ink, fontSize = 17.sp)
                        if (info != null) Text(info, Modifier.padding(top = 3.dp), fontSize = 14.sp, color = Pantry.hint,
                            maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    if (sorting) {
                        val first = if (group == null && labels.keys.first() == PickerAxis.GROUP.id) 1 else 0
                        fun move(step: Int) {
                            save(catalog.move(group?.id ?: id, if (group != null) id else null, step))
                            if (index + step >= limit) limit += 32
                        }
                        if (index > first) PantryLink("上移", Pantry.jade) { move(-1) } else Spacer(Modifier.width(48.dp))
                        if (index >= first && index < labels.size - 1) PantryLink("下移", Pantry.jade) { move(1) }
                        else Spacer(Modifier.width(48.dp))
                    } else {
                        if (group == null) Text("${groups.getValue(id).tags.size} 个标签", Modifier.padding(end = 8.dp),
                            fontSize = 14.sp, color = Pantry.hint)
                        Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 15.dp) }
                    }
                }
            }
        }
        shown += section.ids.size
    }
    val total = sections.sumOf { it.ids.size }
    if (total > limit) PantryLink("继续查看 · 还剩 ${total - limit} 项", Pantry.jade) { limit += 32 }
}
