package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val tint = Color(0xffe2efe4)

/** 显示模型或图片的实际提供方；外观可能已被只带素材的包覆盖。 */
private fun PackLibrary.appearanceSource(food: PackFood) =
    provider(food.directory + "model.tray") ?: provider(food.directory + "preview.webp")

@Composable
internal fun DishAppearanceHero(dish: MenuDish, choose: () -> Unit) {
    val library = LocalPackLibrary.current
    val food = library.foods[dish.foodId]
    val pack = remember(library, food) { food?.let(library::appearanceSource) }
    val title = when {
        food != null -> food.name
        dish.photo != null -> "我的照片"
        else -> "菜名签"
    }
    val origin = when {
        food != null -> (pack ?: library.source(food.id))?.manifest?.name
        dish.foodId != null -> "缺包，暂用菜名签"
        else -> null
    }
    Row(Modifier.fillMaxWidth().heightIn(min = 168.dp)
        .background(Brush.linearGradient(listOf(Color(0xfff8eccf), Pantry.soft))),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(1.25f).height(168.dp).padding(horizontal = 10.dp),
            contentAlignment = Alignment.Center) {
            Box(Modifier.align(Alignment.TopStart).padding(start = 12.dp, top = 16.dp).size(102.dp)
                .background(Brush.verticalGradient(listOf(Color(0x52e7ae62), Color.Transparent)), CircleShape))
            when {
                dish.photo != null -> PickerImage(dish, Modifier.rotate(-3f).size(136.dp)
                    .shadow(4.dp, RoundedCornerShape(13.dp)).background(Pantry.paper).padding(4.dp))
                pack != null -> PickerImage(dish, Modifier.fillMaxSize().padding(vertical = 4.dp))
                else -> DishNamePlaque(dish.name, Modifier.fillMaxWidth(.88f).height(94.dp))
            }
        }
        Column(Modifier.weight(1f).padding(end = 12.dp).padding(vertical = 10.dp)) {
            Text("当前外观", fontSize = 13.sp, color = Pantry.hint)
            Text(title, Modifier.padding(vertical = 4.dp), style = ink(23, Pantry.ink),
                maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (origin != null) Text(origin, color = Pantry.hint, fontSize = 13.sp,
                maxLines = 2, overflow = TextOverflow.Ellipsis)
            Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = choose),
                contentAlignment = Alignment.CenterStart) {
                Row(Modifier.background(Pantry.paper, CircleShape).border(1.dp, Pantry.jade.copy(.48f), CircleShape)
                    .padding(horizontal = 13.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Mark(Symbol.Again, Pantry.jade, 17.dp)
                    Text(" 换外观", color = Pantry.jade, fontSize = 15.sp)
                }
            }
        }
    }
    PantryRule()
}

@Composable
private fun DishNamePlaque(name: String, modifier: Modifier) {
    val shape = RoundedCornerShape(9.dp)
    Box(modifier.rotate(-5f).shadow(4.dp, shape)
        .background(Brush.verticalGradient(listOf(Color(0xfffff1ce), Color(0xffe8c995))))
        .border(2.dp, Pantry.jade, shape).padding(5.dp)
        .border(1.dp, Pantry.jade.copy(.5f), RoundedCornerShape(6.dp)).padding(8.dp),
        contentAlignment = Alignment.Center) {
        Text(name.ifBlank { "菜名签" }, style = ink(19, Pantry.jade), textAlign = TextAlign.Center,
            maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

/** 外观搜索直接查资源包，不能因菜单已有同款或改过菜名就找不到它。 */
private fun PackLibrary.findLooks(query: String): List<PackFood> {
    if (query.isBlank()) return foods.values.toList()
    val terms = query.trim().lowercase().split(Regex("""[\s\p{Z}]+"""))
    return foods.values.filter { food ->
        val text = buildList {
            add(food.name)
            add(food.id)
            addAll(food.aliases)
            addAll(food.categories)
            for (label in labels.tagsFor(food.id)) add(label.name)
            source(food.id)?.manifest?.let { add(it.name) }
        }.joinToString(" ").lowercase()
        terms.all { it in text }
    }
}

@Composable
internal fun ColumnScope.DishAppearancePicker(
    input: DishInput, busy: Boolean, error: String, variant: DishVariant?,
    inherit: () -> Unit, select: (String, Boolean) -> Unit,
    sign: () -> Unit, photo: () -> Unit,
) {
    val library = LocalPackLibrary.current
    val dish = input.dish
    val foodId = if (variant == null) dish.foodId else variant.appearance?.foodId
    val hasPhoto = if (variant == null) dish.photo != null else variant.appearance?.photo != null
    val canFill = variant == null && dish.id.isEmpty() && !input.copied
    var fill by rememberSaveable { mutableStateOf(canFill) }
    var query by rememberSaveable { mutableStateOf("") }
    val focus = LocalFocusManager.current
    val results = remember(query, library) { library.findLooks(query) }
    val grid = rememberLazyGridState()
    LaunchedEffect(query) { grid.scrollToItem(0) }
    PickerSearch(query, { query = it }, { focus.clearFocus() }, Modifier.fillMaxWidth()
        .padding(horizontal = 16.dp, vertical = 10.dp))
    LazyVerticalGrid(columns = GridCells.Fixed(2), modifier = Modifier.weight(1f).fillMaxWidth(), state = grid,
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 18.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        item(span = { GridItemSpan(maxLineSpan) }) {
            Column {
                if (variant != null) {
                    PantryButton(if (variant.appearance == null) "正在沿用单品外观" else "沿用单品外观",
                        Modifier.fillMaxWidth(), enabled = !busy && variant.appearance != null, action = inherit)
                    Spacer(Modifier.height(10.dp))
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    PantryButton(if (busy) "保存中…" else if (hasPhoto) "换照片" else "选照片",
                        Modifier.weight(1f), enabled = !busy, action = photo)
                    PantryButton("菜名签", Modifier.weight(1f), enabled = !busy, action = sign)
                }
                if (error.isNotEmpty()) PantryError(error)
                if (canFill) {
                    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp)
                        .toggleable(fill, enabled = !busy, role = Role.Checkbox) { fill = it },
                        verticalAlignment = Alignment.CenterVertically) {
                        PresetCheck(fill)
                        Text("带入未编辑的菜名和标签", Modifier.padding(start = 9.dp),
                            fontSize = 15.sp, color = Pantry.ink)
                    }
                } else Text(if (variant == null) "只换外观，菜名和标签保持不变" else "只替换这一行的外观",
                    Modifier.padding(vertical = 12.dp),
                    color = Pantry.hint, fontSize = 14.sp)
                Text("菜品库", Modifier.semantics { heading() }, style = ink(17, Pantry.ink))
                if (results.isEmpty()) Text(if (query.isBlank()) "暂无可用外观，可以选照片或用菜名签"
                    else "没找到匹配的外观，试试其他关键词", Modifier.padding(vertical = 16.dp),
                    color = Pantry.hint, fontSize = 15.sp)
            }
        }
        items(results, key = { it.id }) { food ->
            val chosen = food.id == foodId
            val shape = RoundedCornerShape(14.dp)
            val pack = remember(library, food) { library.appearanceSource(food) }
            Box(Modifier.fillMaxWidth().clip(shape).background(if (chosen) tint else Pantry.soft)
                .border(1.dp, if (chosen) Pantry.jade else Pantry.edge, shape)
                .selectable(chosen, enabled = !busy, role = Role.RadioButton) { select(food.id, fill) }
                .padding(8.dp)) {
                Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Box(Modifier.fillMaxWidth().height(100.dp), contentAlignment = Alignment.Center) {
                        if (pack != null) PickerImage(MenuDish("", food.name, foodId = food.id), Modifier.fillMaxSize())
                        else DishNamePlaque(food.name, Modifier.fillMaxWidth(.85f).height(74.dp))
                    }
                    Text(food.name, style = ink(16, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
                    Text((pack ?: library.source(food.id))?.manifest?.name ?: food.id,
                        color = Pantry.hint, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                if (chosen) Box(Modifier.align(Alignment.TopEnd)) { Mark(Symbol.Check, Pantry.gilt, 22.dp) }
            }
        }
    }
}

@Composable
internal fun ColumnScope.DishPresetPicker(draft: EditBasket, cancel: () -> Unit, apply: (Set<String>) -> Unit) {
    val library = LocalPackLibrary.current
    val input = remember(draft) { draft.inputDish() }
    val food = library.foods[input.foodId]
    val options = remember(draft, library) { draft.presetOptions(library) }
    var selected by rememberSaveable(options) {
        mutableStateOf(options.filter { it.problem == null }.map { it.key })
    }
    Column(Modifier.fillMaxWidth().weight(1f).verticalScroll(rememberScrollState()).padding(16.dp)) {
        if (food != null) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                PickerImage(MenuDish("", food.name, foodId = food.id), Modifier.size(90.dp, 76.dp))
                Column(Modifier.weight(1f).padding(start = 12.dp)) {
                    Text(food.name, style = ink(21, Pantry.ink))
                    Text(library.source(food.id)?.manifest?.name ?: food.id, fontSize = 14.sp, color = Pantry.hint)
                }
            }
        }
        val heading = when {
            food == null -> "缺少这份预设，请先补包"
            options.isEmpty() -> "已与预设一致"
            else -> "选择要带入的属性"
        }
        Text(heading, Modifier.padding(vertical = 14.dp).semantics { heading() }, style = ink(17, Pantry.ink))
        for (option in options) {
            PantryRule()
            val checked = option.key in selected
            Row(Modifier.fillMaxWidth().heightIn(min = 68.dp).toggleable(checked,
                enabled = option.problem == null, role = Role.Checkbox) { check ->
                selected = if (check) selected + option.key else selected - option.key
            }.padding(vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                PresetCheck(checked)
                Column(Modifier.weight(1f).padding(start = 12.dp)) {
                    Text(option.label, color = Pantry.hint, fontSize = 14.sp)
                    option.problem?.let { Text(it, color = Pantry.seal, fontSize = 14.sp) }
                    Row(Modifier.fillMaxWidth().padding(top = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(option.before, Modifier.weight(1f, false), color = Pantry.ink, fontSize = 16.sp)
                        Text("  →  ", color = Pantry.hint, fontSize = 16.sp)
                        Text(option.after, Modifier.weight(1f, false), style = ink(16, Pantry.jade))
                    }
                }
            }
        }
        if (options.isNotEmpty()) {
            PantryRule()
            Text("未勾选的内容保持原样", Modifier.padding(top = 10.dp), fontSize = 14.sp, color = Pantry.hint)
        }
    }
    PantryRule()
    Row(Modifier.fillMaxWidth().padding(14.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        if (options.isEmpty()) PantryButton("完成", Modifier.weight(1f), primary = true, action = cancel)
        else {
            PantryButton("取消", Modifier.weight(1f), action = cancel)
            PantryButton("套用所选 · ${selected.size}", Modifier.weight(1.6f),
                primary = true, enabled = selected.isNotEmpty()) { apply(selected.toSet()) }
        }
    }
}

@Composable
private fun PresetCheck(checked: Boolean) {
    val shape = RoundedCornerShape(5.dp)
    Box(Modifier.size(21.dp).background(if (checked) Pantry.jade else Pantry.paper, shape)
        .border(1.dp, if (checked) Pantry.jade else Pantry.hint, shape), contentAlignment = Alignment.Center) {
        if (checked) Text("✓", style = ink(15, Pantry.gilt))
    }
}
