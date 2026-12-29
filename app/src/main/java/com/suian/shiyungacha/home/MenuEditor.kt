package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun MenuEditorList(
    menu: MealMenu, menus: List<MealMenu>, selectedId: String?, saved: Boolean, adding: Boolean,
    actions: PickerActions, transfer: MenuTransfer, close: () -> Unit, rename: () -> Unit, categories: () -> Unit,
) {
    Sheet("菜单管理", close, {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PantryLink("取消编辑") { close(); actions.cancel() }
            if (!adding && saved) PantryLink("删除这套菜单") { close(); actions.delete() }
        }
    }) {
        Text(menu.name, style = ink(21, Pantry.ink))
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PantryLink("菜单改名", action = rename)
            PantryLink("管理分类", action = categories)
        }
        if (!adding) {
            Text(menu.exportSummary, color = if (menu.dishes.any { it.photo != null }) Pantry.seal else Pantry.hint,
                fontSize = 14.sp, lineHeight = 20.sp)
            Row(Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 14.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                PantryButton("导出菜单", Modifier.weight(1f)) { close(); transfer.export(menu) }
                PantryButton("导入菜单", Modifier.weight(1f)) { close(); transfer.importMenu() }
            }
            menus.filterNot { it.id == menu.id }.forEach { other ->
                PantryRule()
                Row(Modifier.fillMaxWidth().heightIn(min = 54.dp)
                    .clickable(role = Role.Button, onClickLabel = "切换菜单") { close(); actions.select(other.id) },
                    verticalAlignment = Alignment.CenterVertically) {
                    Text(other.name, Modifier.weight(1f), style = ink(18, Pantry.ink))
                    Text(if (selectedId == other.id) "首页使用" else "${other.dishes.size} 道",
                        color = Pantry.hint, fontSize = 14.sp)
                }
            }
            PantryButton("＋ 新建菜单", Modifier.fillMaxWidth(), primary = true) { close(); actions.create() }
        }
    }
}

@Composable
internal fun PantryChosen(
    menu: MealMenu, images: Map<String, ImageBitmap>, close: () -> Unit,
    remove: (MenuDish) -> Unit, edit: (MenuDish) -> Unit,
) {
    val categories = PickerAxis.GROUP.options(menu.categories)
    val occurrences = remember(menu.dishes) { menu.dishes.groupingBy { it.name }.eachCount() }
    val library = LocalPackLibrary.current
    Sheet("已选 ${menu.dishes.size} 道", close, {
        PantryButton("继续挑菜", Modifier.fillMaxWidth(), primary = true, action = close)
    }) {
        menu.dishes.forEach { dish ->
            key(dish.id) {
                Row(Modifier.fillMaxWidth().heightIn(min = 64.dp), verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.weight(1f).heightIn(min = 56.dp).clickable(role = Role.Button,
                        onClickLabel = "编辑菜品和分类") { edit(dish) }, verticalAlignment = Alignment.CenterVertically) {
                        PickerImage(dish, images[dish.model], Modifier.size(54.dp, 45.dp))
                        Column(Modifier.weight(1f).padding(horizontal = 7.dp)) {
                            Text(dish.name, style = ink(17, Pantry.ink))
                            library.pickerSource(dish, occurrences.getValue(dish.name) > 1)?.let {
                                Text(it, fontSize = 13.sp, color = Pantry.jade)
                            }
                            Text(PickerAxis.GROUP.values(dish).joinToString(" · ") { categories[it] ?: UNGROUPED },
                                fontSize = 13.sp, color = Pantry.hint)
                        }
                        Mark(Symbol.Pen, Pantry.jade, 18.dp)
                    }
                    Box(Modifier.size(48.dp).clickable(role = Role.Button) { remove(dish) }
                        .semantics { contentDescription = "移除${dish.name}" }, contentAlignment = Alignment.Center) {
                        Box(Modifier.size(17.dp, 2.dp).background(Pantry.seal))
                    }
                }
                PantryRule()
            }
        }
        if (menu.dishes.isEmpty()) Text("还没选菜", style = ink(18, Pantry.hint))
    }
}

private enum class CategoryPage { LIST, NAME, REMOVE }

@Composable
internal fun MenuEditorCategories(draft: EditBasket, close: () -> Unit, change: (EditBasket) -> Unit) {
    var page by rememberSaveable { mutableStateOf(CategoryPage.LIST) }
    var active by rememberSaveable { mutableStateOf<String?>(null) }
    val menu = draft.menu
    val current = menu.categories.find { it.id == active }
    val back = { page = CategoryPage.LIST }
    when (page) {
        CategoryPage.LIST -> Sheet("管理分类", close, {
            PantryButton("＋ 新建分类", Modifier.fillMaxWidth(), primary = true) {
                active = null
                page = CategoryPage.NAME
            }
        }) {
            menu.categories.forEach { group ->
                Row(Modifier.fillMaxWidth().heightIn(min = 52.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(group.name, Modifier.weight(1f), style = ink(18, Pantry.ink))
                    if (group.id != UNGROUPED) {
                        PantryLink("改名", color = Pantry.jade) { active = group.id; page = CategoryPage.NAME }
                        PantryLink("删除") { active = group.id; page = CategoryPage.REMOVE }
                    }
                }
                PantryRule()
            }
        }
        CategoryPage.NAME -> MenuEditorName(if (current == null) "新建分类" else "分类改名",
            current?.name.orEmpty(), back) { value ->
            val next = menu.category(active, value)
            if (next != null) {
                change(draft.copy(menu = next))
                back()
            }
            next != null
        }
        CategoryPage.REMOVE -> if (current != null) RemoveCategory(draft, current, back) {
            change(it)
            back()
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun RemoveCategory(draft: EditBasket, group: MenuCategory, back: () -> Unit, change: (EditBasket) -> Unit) {
    val references = draft.references(group.id)
    var choices by remember(group.id) { mutableStateOf(emptyMap<Int, String?>()) }
    Sheet("删除分类", back, {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PantryButton("取消", Modifier.weight(1f), action = back)
            PantryButton("删除分类", Modifier.weight(1.5f), primary = true,
                enabled = choices.keys.containsAll(references.keys)) {
                draft.removeCategory(group.id, choices)?.let(change)
            }
        }
    }) {
        Text("删除「${group.name}」会保留菜品。", style = ink(17, Pantry.ink))
        if (references.isNotEmpty()) Text("每处引用都要选好去处。份数会合并，菜品不转类。",
            fontSize = 14.sp, color = Pantry.hint)
        references.forEach { (index, plan) ->
            val which = if (index == CURRENT_PLAN) "本次份数" else "搭配 · ${plan.name}"
            Text("$which　${group.name} × ${plan.counts[group.id]}", Modifier.padding(top = 14.dp),
                style = ink(16, Pantry.ink))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                draft.menu.categories.filterNot { it.id == group.id }.forEach { other ->
                    PantryTag("改为${other.name}", choices[index] == other.id) {
                        choices = choices + (index to other.id)
                    }
                }
                val remove = when {
                    plan.counts.size > 1 -> "移除这项"
                    index == CURRENT_PLAN -> "改为任选一份"
                    else -> "移除整套搭配"
                }
                PantryTag(remove, index in choices && choices[index] == null) { choices = choices + (index to null) }
            }
            PantryRule()
        }
    }
}

@Composable
internal fun MenuEditorName(title: String, initial: String, close: () -> Unit, submit: (String) -> Boolean) {
    var input by rememberSaveable { mutableStateOf(initial) }
    var error by rememberSaveable { mutableStateOf("") }
    val accept = {
        val next = input.singleLineName().trim()
        if (!next.hasVisibleName()) error = "请填写名称"
        else if (!submit(next)) error = "这个名称已使用，请换一个"
    }
    Sheet(title, close, {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PantryButton("取消", Modifier.weight(1f), action = close)
            PantryButton("确定", Modifier.weight(1.5f), primary = true, action = accept)
        }
    }) {
        PantryField(title, input, "填写$title", { input = it; error = "" }, accept)
        if (error.isNotEmpty()) PantryError(error)
    }
}

@Composable
internal fun PantryError(message: String) {
    Text(message, Modifier.semantics { liveRegion = LiveRegionMode.Polite }.padding(vertical = 4.dp),
        color = Pantry.seal, fontSize = 15.sp)
}

@Composable
internal fun PantryField(label: String, input: String, hint: String, update: (String) -> Unit, done: () -> Unit) {
    val focus = remember { FocusRequester() }
    BasicTextField(input, { update(it.singleLineName()) }, singleLine = true,
        textStyle = ink(18, Pantry.ink), cursorBrush = SolidColor(Pantry.seal),
        modifier = Modifier.fillMaxWidth().heightIn(min = 50.dp).background(Pantry.paper, RoundedCornerShape(10.dp))
            .border(1.dp, Pantry.edge, RoundedCornerShape(10.dp)).focusRequester(focus)
            .semantics { contentDescription = label }.padding(horizontal = 12.dp, vertical = 10.dp),
        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { done() }),
        decorationBox = { editor ->
            Box(contentAlignment = Alignment.CenterStart) {
                if (input.isEmpty()) Text(hint, fontSize = 16.sp, color = Pantry.hint)
                editor()
            }
        })
    LaunchedEffect(Unit) { focus.requestFocus() }
}

@Composable
internal fun PantryTag(text: String, chosen: Boolean, action: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).toggleable(chosen, role = Role.Checkbox) { action() },
        contentAlignment = Alignment.Center) {
        val shape = RoundedCornerShape(9.dp)
        Text(text, Modifier.background(if (chosen) Pantry.jade else Pantry.paper, shape)
            .border(1.dp, if (chosen) Pantry.jade else Pantry.edge, shape).padding(11.dp, 7.dp),
            color = if (chosen) Pantry.gilt else Pantry.ink, fontSize = 15.sp)
    }
}

@Composable
internal fun PantryLink(label: String, color: Color = Pantry.seal, action: () -> Unit) {
    Box(Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp).clip(RoundedCornerShape(8.dp))
        .clickable(role = Role.Button, onClick = action).padding(horizontal = 6.dp),
        contentAlignment = Alignment.Center) {
        Text(label, color = color, fontSize = 14.sp, textAlign = TextAlign.Center)
    }
}
