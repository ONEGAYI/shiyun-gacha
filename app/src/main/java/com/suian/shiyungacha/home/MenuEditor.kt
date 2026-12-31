package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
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
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun MenuEditorList(
    menu: MealMenu, menus: List<MealMenu>, selectedId: String?, saved: Boolean, adding: Boolean,
    actions: PickerActions, transfer: MenuTransfer, close: () -> Unit, rename: () -> Unit,
    tags: () -> Unit, pending: Boolean, updates: () -> Unit, prices: () -> Unit,
) {
    Sheet("菜单管理", close, {
        MenuLine()
        Row(Modifier.fillMaxWidth().padding(top = 4.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            PantryLink("取消编辑", Pantry.hint) { close(); actions.cancel() }
            if (!adding && saved) PantryLink("删除这套菜单", removalInk) { close(); actions.delete() }
        }
    }) {
        Row(Modifier.fillMaxWidth().background(Pantry.jade, RoundedCornerShape(14.dp))
            .padding(start = 16.dp, end = 10.dp, top = 12.dp, bottom = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f).padding(end = 8.dp)) {
                Text("当前菜单 · ${menu.dishes.size} 道菜", color = Color(0xffc7e2d7), fontSize = 14.sp)
                Text(menu.name, Modifier.padding(top = 3.dp).semantics { heading() },
                    style = ink(22, Pantry.gilt), maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Row(Modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(8.dp))
                .clickable(role = Role.Button, onClick = rename).padding(horizontal = 5.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Mark(Symbol.Pen, Pantry.gilt, 17.dp)
                Text("菜单改名", Modifier.padding(start = 5.dp), color = Pantry.gilt, fontSize = 15.sp)
            }
        }
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            MenuTool("管理标签", Symbol.Journal, tags)
            MenuSplit()
            MenuTool("餐品更新", Symbol.Again, updates, pending)
        }
        if (menu.dishes.isNotEmpty()) {
            MenuLine()
            Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = prices),
                verticalAlignment = Alignment.CenterVertically) {
                SettingLabel("批量标价", "按标签找菜，逐道填价或统一设置。", Modifier.weight(1f))
                MenuArrow()
            }
        }
        if (!adding) {
            MenuSection("菜单文件")
            MenuFileAction("导出菜单", menu.exportSummary, menu.sharedPhotoNames.isNotEmpty()) {
                close(); transfer.export(menu)
            }
            MenuFileAction("导入菜单") { close(); transfer.importMenu() }
            val others = menus.filterNot { it.id == menu.id }
            if (others.isNotEmpty()) MenuSection("切换菜单")
            others.forEach { other ->
                Row(Modifier.fillMaxWidth().heightIn(min = 54.dp)
                    .clickable(role = Role.Button, onClickLabel = "切换菜单") { close(); actions.select(other.id) },
                    verticalAlignment = Alignment.CenterVertically) {
                    Text(other.name, Modifier.weight(1f).padding(end = 10.dp), fontSize = 16.sp,
                        color = Pantry.ink, fontWeight = FontWeight.Medium)
                    Text(if (selectedId == other.id) "首页使用" else "${other.dishes.size} 道",
                        color = Pantry.hint, fontSize = 14.sp)
                    MenuArrow()
                }
            }
            Spacer(Modifier.height(12.dp))
            PantryButton("＋ 新建菜单", Modifier.fillMaxWidth(), primary = true) { close(); actions.create() }
        }
    }
}

private val removalInk = Color(0xff824b31)

@Composable
private fun MenuLine() = Box(Modifier.fillMaxWidth().height(1.dp).background(Pantry.hint.copy(.24f)))

@Composable
private fun MenuSplit() = Box(Modifier.width(1.dp).height(20.dp).background(Pantry.hint.copy(.28f)))

@Composable
private fun MenuArrow() {
    Box(Modifier.padding(start = 10.dp).rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 16.dp) }
}

@Composable
private fun MenuSection(title: String) {
    Row(Modifier.fillMaxWidth().padding(top = 12.dp, bottom = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(title, Modifier.padding(end = 12.dp).semantics { heading() }, style = ink(18, Pantry.jade))
        MenuLine()
    }
}

@Composable
private fun RowScope.MenuTool(title: String, symbol: Symbol, action: () -> Unit, pending: Boolean = false) {
    Row(Modifier.weight(1f).heightIn(min = 56.dp).clickable(role = Role.Button, onClick = action)
        .semantics { if (pending) stateDescription = "有待确认的更新" },
        horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        Mark(symbol, Pantry.jade, 18.dp)
        Text(title, Modifier.padding(start = 7.dp), color = Pantry.jade, fontSize = 15.sp,
            fontWeight = FontWeight.Medium)
        if (pending) Box(Modifier.padding(start = 6.dp).size(8.dp).background(Pantry.red, CircleShape))
    }
}

@Composable
private fun MenuFileAction(
    label: String, summary: String? = null, photos: Boolean = false, action: () -> Unit,
) {
    Row(Modifier.fillMaxWidth().heightIn(min = 50.dp).clickable(role = Role.Button, onClick = action)
        .padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Canvas(Modifier.size(22.dp)) {
            scale(size.width / 24f, size.height / 24f, Offset.Zero) {
                fun line(x: Float, y: Float, a: Float, b: Float) =
                    drawLine(Pantry.jade, Offset(x, y), Offset(a, b), 1.9f, StrokeCap.Round)
                line(3f, 16f, 3f, 21f); line(3f, 21f, 21f, 21f); line(21f, 21f, 21f, 16f)
                val tip = if (summary == null) 15f else 3f
                line(12f, 3f, 12f, 15f)
                line(7f, 9f, 12f, tip); line(17f, 9f, 12f, tip)
            }
        }
        Column(Modifier.weight(1f).padding(start = 12.dp)) {
            Text(label, color = Pantry.ink, fontWeight = FontWeight.Medium, fontSize = 16.sp)
            if (summary != null) Text(summary, Modifier.padding(top = 3.dp),
                color = if (photos) removalInk else Pantry.hint, fontSize = 14.sp, lineHeight = 20.sp)
        }
        MenuArrow()
    }
}

@Composable
internal fun PantryChosen(
    menu: MealMenu, close: () -> Unit,
    remove: (MenuDish) -> Unit, duplicate: (MenuDish) -> Unit, edit: (MenuDish) -> Unit,
) {
    val categories = menu.tagFacets().find { it.id == PickerAxis.GROUP.id && it.enabled }?.tags
    val library = LocalPackLibrary.current
    Sheet("已选 ${menu.dishes.size} 道", close, {
        PantryButton("继续挑菜", Modifier.fillMaxWidth(), primary = true, action = close)
    }) {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val compact = maxWidth < 300.dp * LocalDensity.current.fontScale
            Column {
                menu.dishes.forEach { dish ->
                    key(dish.id) {
                        val face = when {
                            dish.photo != null -> "照片"
                            dish.foodId == null -> "菜名签"
                            dish.foodId !in library.foods -> "待补包"
                            else -> library.foods.getValue(dish.foodId).name.takeUnless { it == dish.name }?.plus("外观")
                        }
                        val groups = PickerAxis.GROUP.values(dish).mapNotNull { categories?.get(it) }
                        val summary = if (dish.variants.isEmpty()) dish.priceFen?.let(::formatFen)
                            else "${dish.variants.size} 种规格"
                        ChosenDish(dish, (groups + listOfNotNull(face, summary)).joinToString(" · "),
                            compact, edit, duplicate, remove)
                        MenuLine()
                    }
                }
                if (menu.dishes.isEmpty()) Text("还没选菜", style = ink(18, Pantry.hint))
            }
        }
    }
}

@Composable
private fun ChosenDish(
    dish: MenuDish, subtitle: String, compact: Boolean,
    edit: (MenuDish) -> Unit, duplicate: (MenuDish) -> Unit, remove: (MenuDish) -> Unit,
) {
    Row(Modifier.fillMaxWidth().heightIn(min = 76.dp), verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1f).heightIn(min = 68.dp).clickable(role = Role.Button,
            onClickLabel = "编辑菜品") { edit(dish) }.padding(vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically) {
            PickerImage(dish, Modifier.size(50.dp, 45.dp))
            Column(Modifier.weight(1f).padding(horizontal = 7.dp)) {
                Text(dish.name, style = ink(17, Pantry.ink))
                if (subtitle.isNotEmpty()) Text(subtitle, Modifier.padding(top = 2.dp),
                    color = Pantry.hint, fontSize = 14.sp, lineHeight = 19.sp)
            }
            Text("编辑", Modifier.background(Color(0xffdcebe0), RoundedCornerShape(8.dp))
                .padding(horizontal = 9.dp, vertical = 7.dp),
                fontSize = 14.sp, color = Pantry.jade, fontWeight = FontWeight.SemiBold)
        }
        val more: @Composable () -> Unit = {
            DishRowAction("复制", "复制${dish.name}为新菜", Pantry.jade) { duplicate(dish) }
            if (!compact) MenuSplit()
            DishRowAction("移除", "移除${dish.name}", removalInk) { remove(dish) }
        }
        if (compact) Column { more() } else Row(verticalAlignment = Alignment.CenterVertically) { more() }
    }
}

@Composable
private fun DishRowAction(label: String, description: String, color: Color, click: () -> Unit) {
    Box(Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp).clip(RoundedCornerShape(8.dp))
        .clickable(role = Role.Button, onClick = click).semantics { contentDescription = description }
        .padding(horizontal = 6.dp), contentAlignment = Alignment.Center) {
        Text(label, color = color, fontSize = 14.sp)
    }
}

@Composable
internal fun MenuEditorName(
    title: String, initial: String, close: () -> Unit, issue: String = "", submit: (String) -> Boolean,
) {
    var input by rememberSaveable { mutableStateOf(initial) }
    var error by rememberSaveable { mutableStateOf(issue) }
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
