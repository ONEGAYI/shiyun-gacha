package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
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
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

private enum class TagTask { CREATE, RENAME, MENUS, SINGLE, USAGE, BATCH, REPLACE, REMOVE, RESET }

@Composable
internal fun TagManager(home: HomeControl, close: () -> Unit) {
    val path = home.path
    val catalog = remember(path) {
        // 直接打开管理页时，当前篮子还可能没有落进 drafts。
        val book = path.basket?.let { path.lobby.edit(it) } ?: path.lobby
        TagCatalog(book, path.panel)
    }
    val menu = path.menu
    var groupId by rememberSaveable { mutableStateOf<String?>(null) }
    var tagId by rememberSaveable { mutableStateOf<String?>(null) }
    var task by rememberSaveable { mutableStateOf<TagTask?>(null) }
    var settings by rememberSaveable(groupId, tagId) { mutableStateOf(false) }
    var sorting by rememberSaveable(groupId, tagId) { mutableStateOf(false) }
    var error by remember { mutableStateOf("") }
    var notice by remember { mutableStateOf("") }
    var undo by remember { mutableStateOf<TagUndo?>(null) }
    val pending = undo?.takeIf { it.available(path.lobby) }
    val group = catalog.groups.find { it.id == groupId }
    val tag = tagId?.takeIf { it in group?.tags.orEmpty() }
    val configure = settings && group != null && tag == null
    val title = group?.tags?.get(tag) ?: group?.name ?: "管理标签"
    fun go(id: String?, value: String? = null) {
        groupId = id
        tagId = value
        task = null
        sorting = false
        settings = false
        error = ""
        notice = ""
    }
    fun back() {
        when {
            sorting -> sorting = false
            configure -> settings = false
            tag != null -> go(group?.id)
            group != null -> go(null)
            else -> close()
        }
    }
    fun save(next: FamilyLobby?): Boolean {
        error = when {
            next == null -> "这项改动暂时不可用，请核对标签和搭配"
            path != home.path -> "菜单刚刚有变化，请重新选择"
            !home.commitBook(next) -> home.notice?.label ?: "保存失败，请重试"
            else -> ""
        }
        if (error.isNotEmpty()) return false
        undo = null
        notice = ""
        return true
    }
    fun show(value: TagTask) { error = ""; task = value }
    val dismiss = { task = null; error = "" }
    Dialog(::back, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Column(Modifier.fillMaxSize().background(Pantry.jade).safeDrawingPadding().imePadding().background(Pantry.soft)) {
            Row(Modifier.fillMaxWidth().background(Pantry.jade).padding(horizontal = 8.dp).heightIn(min = 58.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.heightIn(min = 48.dp).width(76.dp).clickable(role = Role.Button) { back() },
                    verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.rotate(90f)) { Mark(Symbol.Down, Pantry.gilt, 19.dp) }
                    Text("返回", color = Pantry.gilt, fontSize = 15.sp)
                }
                Text(title, Modifier.weight(1f).semantics { heading() }, style = ink(22, Pantry.gilt),
                    maxLines = 2, textAlign = TextAlign.Center, overflow = TextOverflow.Ellipsis)
                Box(Modifier.width(76.dp), contentAlignment = Alignment.CenterEnd) {
                    if (tag != null) PantryLink("改名", Pantry.gilt) { show(TagTask.RENAME) }
                    else if (group != null && !sorting) PantryLink("使用情况", Pantry.gilt) { show(TagTask.USAGE) }
                }
            }
            if (group != null && tag == null && !sorting) {
                GroupTabs(configure) { settings = it; error = "" }
            }
            if (error.isNotEmpty() && task == null) Box(Modifier.padding(horizontal = 16.dp)) { PantryError(error) }
            if (pending != null || notice.isNotEmpty()) {
                Row(Modifier.fillMaxWidth().background(Pantry.soft).heightIn(min = 48.dp).padding(horizontal = 16.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Text(pending?.label ?: notice, Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite },
                        color = Pantry.jade, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    if (pending != null) PantryLink("撤销") {
                        if (pending.restore(home.book, ::save)) notice = "已恢复标签和菜品关联"
                    }
                }
            }
            key(groupId, tagId, configure, sorting) {
                Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())
                    .padding(horizontal = 16.dp, vertical = 14.dp)) {
                    when {
                        group != null && tag != null -> {
                            Text("所属标签组 · ${group.name}", color = Pantry.hint, fontSize = 14.sp)
                            if (group.id == PickerAxis.GROUP.id && menu != null && menu.categories.none { it.id == tag }) {
                                PantryLink("＋ 加入「${menu.name}」的类别", Pantry.jade) {
                                    save(catalog.includeCategory(tag, menu.id))
                                }
                            }
                            TagUsage(catalog, group, tag)
                            Spacer(Modifier.height(20.dp))
                            PantryLink("删除标签") { show(TagTask.REMOVE) }
                        }
                        group != null && configure ->
                            GroupOptions(catalog, group, menu, ::save, ::show)
                        else -> TagListing(catalog, menu, group, sorting, { sorting = true }, ::save, ::go)
                    }
                }
            }
            if (!configure) {
                PantryRule()
                Row(Modifier.fillMaxWidth().background(Pantry.paper).padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    when {
                        sorting -> PantryButton("完成排序", Modifier.weight(1f), primary = true) { sorting = false }
                        group != null && tag != null -> {
                            if (group.tags.size > 1) PantryLink("合并或替换", Pantry.jade) { show(TagTask.REPLACE) }
                            PantryButton("批量标注", Modifier.weight(1f), primary = true) { show(TagTask.BATCH) }
                        }
                        else -> {
                            if (group == null) PantryButton("重置预设", Modifier.weight(0.72f)) { show(TagTask.RESET) }
                            PantryButton(if (group == null) "＋ 新建标签组" else "＋ 新建标签",
                                Modifier.weight(1f), primary = true) { show(TagTask.CREATE) }
                        }
                    }
                }
            }
        }
        when (task) {
            TagTask.RESET -> {
                val restored = remember(catalog) { catalog.book.restoreTagDefaults() }
                TagResetSheet(restored != catalog.book, dismiss) {
                    save(restored).also { if (it) notice = "已补齐内置标签组和标签" }
                }
            }
            TagTask.CREATE, TagTask.RENAME -> {
                val adding = task == TagTask.CREATE
                val kind = if ((adding && group == null) || (!adding && tag == null)) "标签组" else "标签"
                TagNameSheet((if (adding) "新建" else "修改") + kind, if (adding) "" else title, dismiss) { value ->
                    val next = when {
                        !adding && group != null -> catalog.rename(group.id, tag, value)
                        group == null -> catalog.createGroup(value, menu?.id)
                        else -> catalog.createTag(group.id, value, menu?.id)
                    }
                    when {
                        next == null -> "名称已使用或不可用，请换一个"
                        !save(next) -> error
                        else -> {
                            if (adding && group == null) go(next.tagLibrary.last().id) else dismiss()
                            ""
                        }
                    }
                }
            }
            TagTask.MENUS -> if (group != null) Sheet("分别设置每套菜单", dismiss, {
                PantryButton("完成", Modifier.fillMaxWidth(), primary = true, action = dismiss)
            }) {
                if (error.isNotEmpty()) PantryError(error)
                for (item in catalog.menus) MenuTagOptions(catalog, group,
                    catalog.book.drafts[item.id]?.menu ?: item, ::save)
            }
            TagTask.USAGE -> if (group != null) Sheet("使用情况", dismiss, {}) { TagUsage(catalog, group) }
            TagTask.SINGLE -> if (group != null) TagSingleSheet(catalog, group, dismiss, ::save)
            TagTask.BATCH -> if (group != null && tag != null) TagBatchSheet(catalog, group, tag, dismiss, ::save)
            TagTask.REPLACE, TagTask.REMOVE -> if (group != null) {
                TagRemoveSheet(catalog, group, tag, task == TagTask.REPLACE, dismiss) { next ->
                    if (!save(next)) false else {
                        if (tag != null && next?.tagLibrary?.find { it.id == group.id }?.tags?.containsKey(tag) == true)
                            dismiss()
                        else {
                            undo = TagUndo("已删除「$title」", catalog.book, home.book)
                            go(if (tag == null) null else group.id)
                        }
                        true
                    }
                }
            }
            null -> Unit
        }
    }
}

@Composable
private fun GroupTabs(settings: Boolean, select: (Boolean) -> Unit) {
    Row(Modifier.fillMaxWidth().background(Pantry.paper).selectableGroup()) {
        for ((index, label) in listOf("标签", "组设置").withIndex()) {
            val active = (index == 1) == settings
            Box(Modifier.weight(1f).heightIn(min = 50.dp)
                .selectable(active, role = Role.Tab) { select(index == 1) },
                contentAlignment = Alignment.Center) {
                Text(label, Modifier.padding(vertical = 11.dp), color = if (active) Pantry.jade else Pantry.hint,
                    fontSize = 16.sp, fontWeight = if (active) FontWeight.Bold else FontWeight.Normal)
                if (active) Box(Modifier.align(Alignment.BottomCenter).width(36.dp).height(3.dp)
                    .background(Pantry.jade, CircleShape))
            }
        }
    }
    PantryRule()
}

@Composable
private fun OptionBlock(title: String, body: @Composable ColumnScope.() -> Unit) {
    Text(title, Modifier.padding(top = 4.dp, bottom = 8.dp).semantics { heading() },
        style = ink(16, Pantry.jade))
    Column(Modifier.fillMaxWidth().background(Pantry.paper, RoundedCornerShape(15.dp))
        .padding(horizontal = 15.dp, vertical = 4.dp), content = body)
    Spacer(Modifier.height(20.dp))
}

@Composable
private fun GroupOptions(
    catalog: TagCatalog, group: DishFacet, menu: MealMenu?, save: (FamilyLobby?) -> Boolean, show: (TagTask) -> Unit,
) {
    if (menu != null) OptionBlock("「${menu.name}」怎么用这组标签？") {
        MenuTagOptions(catalog, group, menu, save, showTitle = false)
        if (catalog.menus.size > 1) {
            PantryRule()
            PantryLink("其他菜单的设置", Pantry.jade) { show(TagTask.MENUS) }
        }
    }
    OptionBlock("所有菜单共用") {
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("标签组名称", fontSize = 16.sp, color = Pantry.ink, fontWeight = FontWeight.Medium)
            Text(group.name, Modifier.weight(1f).padding(horizontal = 8.dp), maxLines = 2,
                overflow = TextOverflow.Ellipsis, textAlign = TextAlign.End, color = Pantry.hint, fontSize = 15.sp)
            PantryLink("改名", Pantry.jade) { show(TagTask.RENAME) }
        }
        PantryRule()
        Row(Modifier.fillMaxWidth().heightIn(min = 62.dp).padding(vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically) {
            SettingLabel("每份菜可选几个标签", if (group.single) "公共标签和所选规格合计最多 1 个，可不选。"
                else "可多选，也可不选。", Modifier.weight(1f).padding(end = 8.dp))
            Row(Modifier.selectableGroup().background(Pantry.soft, RoundedCornerShape(11.dp)).padding(3.dp)) {
                for (single in listOf(true, false)) {
                    val on = group.single == single
                    Box(Modifier.clip(RoundedCornerShape(9.dp)).background(if (on) Pantry.jade else Pantry.soft)
                        .selectable(on, role = Role.RadioButton) {
                            if (single && !on) show(TagTask.SINGLE)
                            if (!single && !on) save(catalog.selection(group.id, false))
                        }.sizeIn(minWidth = 62.dp, minHeight = 48.dp), contentAlignment = Alignment.Center) {
                        Text(if (single) "单选" else "多选", Modifier.padding(horizontal = 6.dp),
                            fontSize = 15.sp, color = if (on) Pantry.gilt else Pantry.ink)
                    }
                }
            }
        }
    }
    Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(13.dp)).background(Pantry.paper)
        .clickable(role = Role.Button) { show(TagTask.REMOVE) }.heightIn(min = 52.dp),
        contentAlignment = Alignment.Center) {
        Text("删除标签组", fontSize = 16.sp, color = Pantry.seal)
    }
}

@Composable
private fun MenuTagOptions(
    catalog: TagCatalog, group: DishFacet, menu: MealMenu, save: (FamilyLobby?) -> Boolean,
    showTitle: Boolean = true,
) {
    val local = menu.tagFacets().find { it.id == group.id } ?: return
    val uses = remember(catalog, group.id, menu.id) { catalog.references(group.id, menuId = menu.id) }
    var blocked by remember(group.id, menu.id) { mutableStateOf(false) }
    val selected = local.tagUse
    if (showTitle) Text("${menu.meal.title} · ${menu.name}", Modifier.padding(top = 14.dp), style = ink(17, Pantry.jade))
    Column(Modifier.selectableGroup()) {
        for (option in TagUse.entries) {
            if (option != TagUse.entries.first()) PantryRule()
            val chosen = option == selected
            Row(Modifier.fillMaxWidth().heightIn(min = 52.dp)
                .selectable(chosen, role = Role.RadioButton) {
                    blocked = !chosen && !option.draw && uses.isNotEmpty()
                    if (!chosen && !blocked) save(catalog.configure(group.id, menu.id, option.enabled, option.draw))
                }, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                SettingLabel(option.title, option.hint(local), Modifier.weight(1f))
                SettingRadioMark(chosen)
            }
        }
    }
    if (blocked) PantryError("以下搭配还在使用这组标签，请先到「这餐怎么搭」调整：" + uses.joinToString("、"))
    if (showTitle) PantryRule()
}
