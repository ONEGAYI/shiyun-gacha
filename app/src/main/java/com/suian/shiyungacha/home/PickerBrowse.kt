package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
internal fun PickerBrowse(
    stock: List<MenuDish>, images: Map<String, ImageBitmap>, picked: Set<String>,
    categories: List<MenuCategory>, filters: Map<PickerAxis, String>, filter: (Map<PickerAxis, String>) -> Unit,
    manage: () -> Unit, toggle: (MenuDish) -> Unit,
) {
    var axis by rememberSaveable { mutableStateOf(PickerAxis.GROUP) }
    var grid by rememberSaveable { mutableStateOf(false) }
    val shelf = remember(stock, axis, filters) { PickerShelf(stock, axis, filters) }
    val names = remember(categories) { PickerAxis.GROUP.options(categories) }
    val library = LocalPackLibrary.current
    val occurrences = remember(stock) { stock.groupingBy { it.name }.eachCount() }
    var inspecting by rememberSaveable { mutableStateOf<String?>(null) }
    inspecting?.let { id ->
        stock.find { it.id == id }?.let { dish ->
            FoodOrigin(dish, library) { inspecting = null }
        }
    }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().selectableGroup()) {
            PickerAxis.entries.forEach { item ->
                val current = axis == item
                Box(Modifier.weight(1f).heightIn(min = 48.dp)
                    .selectable(current, role = Role.Tab) { axis = item }
                    .semantics { if (item in filters) stateDescription = "已筛选" },
                    contentAlignment = Alignment.Center) {
                    Box {
                        Text(item.label, color = if (current) Pantry.seal else Pantry.hint, fontSize = 16.sp,
                            fontWeight = if (current) FontWeight.Bold else FontWeight.Normal)
                        if (item in filters) Box(Modifier.align(Alignment.TopEnd).offset(x = 8.dp, y = 1.dp)
                            .size(5.dp).background(Pantry.seal, CircleShape))
                    }
                    if (current) Box(Modifier.align(Alignment.BottomCenter).padding(bottom = 3.dp)
                        .size(32.dp, 4.dp).rotate(-3f).background(Pantry.seal, RoundedCornerShape(80, 15, 60, 10)))
                }
            }
        }
        PantryRule()
        if (filters.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f).horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    filters.forEach { (key, tag) ->
                        val text = if (key == PickerAxis.GROUP) names[tag] ?: tag else tag
                        Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = "移除筛选") {
                            filter(filters - key)
                        }, contentAlignment = Alignment.Center) {
                            Row(Modifier.background(Pantry.wash, RoundedCornerShape(8.dp)).padding(8.dp, 5.dp),
                                verticalAlignment = Alignment.CenterVertically) {
                                Text(text, color = Pantry.seal, fontSize = 14.sp)
                                Mark(Symbol.Close, Pantry.seal, 16.dp)
                            }
                        }
                    }
                }
                PantryLink("清空筛选", color = Pantry.hint) { filter(emptyMap()) }
            }
            PantryRule()
        }
        Row(Modifier.fillMaxSize()) {
            key(axis) {
                Column(Modifier.fillMaxWidth(.23f).widthIn(min = 72.dp).fillMaxHeight().background(Pantry.soft)
                    .verticalScroll(rememberScrollState()).selectableGroup().padding(vertical = 5.dp)) {
                    fun apply(tag: String?) = filter(if (tag == null) filters - axis else filters + (axis to tag))
                    PickerLabel("全部", shelf.count(null), axis !in filters, true) { apply(null) }
                    axis.options(categories).forEach { (tag, text) ->
                        val count = shelf.count(tag)
                        if (axis == PickerAxis.GROUP || stock.any { tag in axis.values(it) } || filters[axis] == tag) {
                            PickerLabel(text, count, filters[axis] == tag, count != 0) { apply(tag) }
                        }
                    }
                }
            }
            Column(Modifier.weight(1f)) {
                Row(Modifier.fillMaxWidth().padding(start = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.weight(1f).semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
                        verticalAlignment = Alignment.CenterVertically) {
                        Text(if (filters.isEmpty()) "全部菜品" else "筛选结果", color = Pantry.ink,
                            fontSize = 14.sp, fontWeight = FontWeight.Bold)
                        Text("  ${shelf.shown.size} 道", color = Pantry.hint, fontSize = 13.sp)
                    }
                    if (axis == PickerAxis.GROUP) PantryLink("管理分类", color = Pantry.jade, action = manage)
                    Box(Modifier.size(48.dp).clickable(role = Role.Button) { grid = !grid }
                        .semantics { contentDescription = if (grid) "切换单列" else "切换双列" },
                        contentAlignment = Alignment.Center) {
                        Canvas(Modifier.size(18.dp)) {
                            val w = size.width / 20
                            if (grid) repeat(3) { i ->
                                drawCircle(Pantry.hint, w * 1.3f, Offset(w * 2, w * (3 + i * 7)))
                                drawLine(Pantry.hint, Offset(w * 6, w * (3 + i * 7)),
                                    Offset(w * 19, w * (3 + i * 7)), w * 1.8f, StrokeCap.Round)
                            } else repeat(4) { i ->
                                drawRect(Pantry.hint, Offset(w * (1 + i % 2 * 11), w * (1 + i / 2 * 11)),
                                    Size(7 * w, 7 * w), style = Stroke(w * 1.8f))
                            }
                        }
                    }
                }
                if (shelf.shown.isEmpty()) {
                    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 18.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(if (filters.isEmpty()) "点手写，添第一道菜" else "没有符合条件的菜",
                            color = Pantry.hint, fontSize = 15.sp)
                        if (filters.isNotEmpty()) PantryLink("清除筛选") { filter(emptyMap()) }
                    }
                } else key(axis, filters, grid) {
                    LazyVerticalGrid(GridCells.Fixed(if (grid) 2 else 1), Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(start = 9.dp, end = 9.dp, bottom = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(9.dp),
                        verticalArrangement = Arrangement.spacedBy(if (grid) 9.dp else 0.dp)) {
                        items(shelf.shown, key = { it.id }) { dish ->
                            val info = if (axis == PickerAxis.GROUP) {
                                listOfNotNull(dish.flavors.firstOrNull(), dish.methods.firstOrNull())
                            } else {
                                listOfNotNull(names[PickerAxis.GROUP.values(dish).first()],
                                    (filters[axis] ?: axis.values(dish).first()).takeUnless { it == UNTAGGED })
                            }
                            val sameName = occurrences.getValue(dish.name) > 1
                            val source = library.pickerSource(dish, sameName)
                            val caption = source ?: info.joinToString(" · ").ifEmpty {
                                if (dish.isHandwritten) "手写菜名" else "菜品库"
                            }
                            val inspect = if (source == null) null else ({ inspecting = dish.id })
                            PickerItem(dish, caption, images[dish.model], dish.id in picked, grid, inspect) {
                                toggle(dish)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun PickerLabel(label: String, count: Int, selected: Boolean, enabled: Boolean, action: () -> Unit) {
    val color = when {
        selected -> Pantry.seal
        !enabled -> Pantry.hint.copy(.6f)
        else -> Pantry.hint
    }
    Box(Modifier.fillMaxWidth().heightIn(min = 52.dp).background(if (selected) Pantry.paper else Pantry.soft)
        .selectable(selected, enabled = enabled, role = Role.RadioButton, onClick = action)
        .semantics { contentDescription = "$label，$count 道" }, contentAlignment = Alignment.Center) {
        Row(Modifier.padding(5.dp).clearAndSetSemantics {}, verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f, false), fontSize = 14.sp, color = color,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal, textAlign = TextAlign.Center)
            Text(" $count", color = color, fontSize = 12.sp)
        }
        if (selected) Box(Modifier.align(Alignment.CenterStart).size(4.dp, 21.dp)
            .background(color, RoundedCornerShape(topEnd = 3.dp, bottomEnd = 3.dp)))
    }
}

@Composable
private fun PickerItem(
    dish: MenuDish, caption: String, preview: ImageBitmap?, checked: Boolean, grid: Boolean,
    inspect: (() -> Unit)?, toggle: () -> Unit,
) {
    val shape = RoundedCornerShape(12.dp)
    val style = if (grid) Modifier.clip(shape).background(if (checked) Pantry.wash else Pantry.soft)
        .border(1.dp, if (checked) Pantry.seal else Pantry.edge, shape)
    else if (checked) Modifier.clip(shape).background(Brush.horizontalGradient(listOf(Pantry.paper, Pantry.wash)))
    else Modifier
    val control = Modifier.fillMaxWidth().then(style)
        .toggleable(checked, role = Role.Checkbox) { toggle() }
    if (grid) {
        Box(control.padding(6.dp)) {
            Column(Modifier.fillMaxWidth().padding(top = 5.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                PickerImage(dish, preview, Modifier.fillMaxWidth().height(74.dp))
                Text(dish.name, color = Pantry.ink, fontWeight = FontWeight.SemiBold, fontSize = 14.sp,
                    textAlign = TextAlign.Center, maxLines = 2, overflow = TextOverflow.Ellipsis)
                if (inspect != null) SourceLink(caption, inspect)
            }
            Box(Modifier.align(Alignment.TopEnd)) { PickerCheck(checked) }
        }
    } else {
        Column {
            PantryRule()
            Row(control.heightIn(min = 84.dp).padding(vertical = 6.dp, horizontal = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                PickerImage(dish, preview, Modifier.fillMaxWidth(.33f).aspectRatio(192f / 152f))
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(dish.name, color = Pantry.ink, fontSize = 16.sp, fontWeight = FontWeight.SemiBold)
                    if (inspect == null) Text(caption, color = Pantry.hint, fontSize = 13.sp)
                    else SourceLink(caption, inspect)
                }
                PickerCheck(checked)
            }
        }
    }
}

@Composable
private fun SourceLink(caption: String, inspect: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = "查看来源", onClick = inspect),
        contentAlignment = Alignment.CenterStart) {
        Text("$caption ›", color = Pantry.jade, fontSize = 14.sp, lineHeight = 19.sp)
    }
}

@Composable
private fun FoodOrigin(dish: MenuDish, library: PackLibrary, close: () -> Unit) {
    val id = dish.foodId ?: return
    val origins = remember(library, id) { library.origins(id) }
    Sheet("餐品来源", close, { PantryButton("返回选菜", Modifier.fillMaxWidth(), primary = true, action = close) }) {
        Text(dish.name, style = ink(21, Pantry.ink))
        Text(id, Modifier.padding(vertical = 6.dp), color = Pantry.seal, fontSize = 15.sp)
        if (!library.defines(id)) {
            Text("缺少餐品，暂用菜名签。补齐后会自动恢复。", color = Pantry.ink, fontSize = 16.sp)
        } else if (library.source(id) == null) {
            Text("预置菜品", style = ink(16, Pantry.jade))
        }
        for ((path, pack) in origins.toSortedMap()) {
            PantryRule()
            Text(path.removePrefix(foodDirectory(id)), Modifier.padding(top = 8.dp), style = ink(16, Pantry.ink))
            Text(pack.manifest.label, Modifier.padding(vertical = 5.dp), color = Pantry.jade, fontSize = 15.sp)
        }
    }
}

@Composable
private fun PickerCheck(checked: Boolean) {
    if (checked) Mark(Symbol.Check, Pantry.gilt, 26.dp)
    else Box(Modifier.size(24.dp).background(Pantry.paper, CircleShape)
        .border(1.dp, Pantry.seal.copy(.7f), CircleShape), contentAlignment = Alignment.Center) {
        Box(Modifier.rotate(45f)) { Mark(Symbol.Close, Pantry.seal, 18.dp) }
    }
}

@Composable
internal fun PickerImage(dish: MenuDish, preview: ImageBitmap?, modifier: Modifier) {
    val context = LocalContext.current.applicationContext
    val photo = dish.photo
    val library = LocalPackLibrary.current
    val directory = dish.foodId?.let(::foodDirectory)
    val model = directory != null && library.provider(directory + "model.tray") != null
    val fromPack = model || directory != null && library.provider(directory + "preview.webp") != null
    if (preview != null && !fromPack) Image(preview, null, modifier)
    else key(library, photo, dish.foodId) {
        val image = if (photo == null && !fromPack) null else produceState<ImageBitmap?>(null) {
            value = withContext(if (fromPack) PackImage.previewWorker else Dispatchers.IO) {
                val bitmap = if (dish.foodId != null) PackImage.preview(library, dish.foodId, 240)
                    else DishPhoto.read(context, photo)
                bitmap?.asImageBitmap()
            }
        }.value
        if (image != null) Image(image, null, modifier.clip(RoundedCornerShape(9.dp)),
            contentScale = if (model) ContentScale.Fit else ContentScale.Crop)
        else Box(modifier, contentAlignment = Alignment.Center) {
            Text(if (dish.isHandwritten) "手写" else "菜品", Modifier.rotate(-4f)
                .background(Color(0xffe8c995), RoundedCornerShape(6.dp))
                .border(1.5.dp, Pantry.jade, RoundedCornerShape(6.dp)).padding(6.dp)
                .clearAndSetSemantics {}, style = ink(14, Pantry.jade))
        }
    }
}
