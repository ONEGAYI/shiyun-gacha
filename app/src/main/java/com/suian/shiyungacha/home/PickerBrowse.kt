package com.suian.shiyungacha

import android.content.Context
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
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
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.core.content.edit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

private const val COLUMN_PREF = "pantry.columns.1"

private val MenuDish.pickerFace get() = when {
    photo != null -> "照片"
    foodId == null -> "菜名签"
    else -> "菜品"
}

internal fun PackLibrary.pickerCaption(
    dish: MenuDish, sameName: Boolean, columns: PickerColumns, tab: PickerTab, filters: Map<String, String>,
    preview: VariantPreview? = columns.preview(dish, filters),
): String {
    val price = (preview?.row?.priceFen ?: dish.priceFen)?.let(::formatFen)
    if (preview == null) {
        val detail = pickerDetail(dish, sameName, columns, tab, filters)
        return if (price == null) detail else "$price · $detail"
    }
    val face = preview.face
    val source = if (sameName || face.foodId?.let { !defines(it) } == true)
        pickerSource(face, sameName) ?: face.pickerFace else null
    val label = preview.label.ifEmpty { "规格 ${dish.variants.indexOf(preview.row) + 1}" }
    val title = if (preview.row.id == dish.defaultVariantId) "默认 $label" else label
    val count = if (preview.count > 1) "共 ${preview.count} 种规格" else null
    return listOfNotNull(price ?: "未标价", title, count, source).joinToString(" · ")
}

private fun PackLibrary.pickerDetail(
    dish: MenuDish, sameName: Boolean, columns: PickerColumns, tab: PickerTab, filters: Map<String, String>,
): String {
    val source = pickerSource(dish, sameName) ?: dish.pickerFace
    if (sameName || dish.foodId?.let { !defines(it) } == true) return source

    fun label(column: PickerTab): String? {
        val key = filters[column.id] ?: column.values(dish).first()
        return if (key == UNGROUPED || key == UNTAGGED) null else column.choices[key]
    }
    val group = PickerAxis.GROUP.id
    if (tab.id != group) label(tab)?.let { active ->
        return listOfNotNull(columns.all[group]?.let(::label), active).joinToString(" · ")
    }
    val flavor = columns.all[PickerAxis.FLAVOR.id]?.let(::label)
    val method = columns.all[PickerAxis.METHOD.id]?.let(::label)
    return listOfNotNull(flavor, method).joinToString(" · ").ifEmpty {
        filters.keys.firstNotNullOfOrNull { id -> if (id == group) null else columns.all[id]?.let(::label) }
            ?: source
    }
}

@Composable
internal fun PickerBrowse(
    stock: List<MenuDish>, picked: Set<String>,
    categories: List<MenuCategory>, requested: Map<String, String>, filter: (Map<String, String>) -> Unit,
    typing: Boolean, manage: () -> Unit, facets: List<DishFacet>? = null, toggle: (MenuDish) -> Unit,
) {
    val context = LocalContext.current.applicationContext
    val prefs = remember(context) { context.getSharedPreferences("kitchen", Context.MODE_PRIVATE) }
    var layout by remember(prefs) { mutableStateOf(PickerLayout.decode(prefs.getString(COLUMN_PREF, null))) }
    var selected by rememberSaveable { mutableStateOf<String?>(null) }
    var grid by rememberSaveable { mutableStateOf(false) }
    var query by rememberSaveable { mutableStateOf("") }
    val focus = LocalFocusManager.current
    val finishInput = { focus.clearFocus() }
    val library = LocalPackLibrary.current
    val columns = remember(stock, stock.freshPickerIds, categories, library, layout, facets) {
        PickerColumns(stock, categories, library.labels, layout, library.foods, facets)
    }
    val tab = columns.active(selected)
    val axis = tab.id
    val group = axis == PickerAxis.GROUP.id
    val filters = remember(columns, requested) { columns.valid(requested) }
    if (requested != filters || selected != axis) SideEffect {
        if (requested != filters) filter(filters)
        selected = axis
    }
    val shelf = remember(columns, axis, filters, query) { columns.shelf(axis, filters, query) }
    val choices = remember(columns, axis) {
        val used = stock.flatMapTo(mutableSetOf()) { tab.values(it) }
        tab.choices.filterKeys { group || it in used }.toList()
    }
    val occurrences = remember(stock) { stock.groupingBy { it.name }.eachCount() }
    var inspecting by rememberSaveable { mutableStateOf<String?>(null) }
    inspecting?.let { id ->
        stock.find { it.id == id }?.let { dish ->
            val preview = columns.preview(dish, filters, query)
            FoodOrigin(preview?.face ?: dish, preview?.row, library, columns) { inspecting = null }
        }
    }
    Column(Modifier.fillMaxSize()) {
        ColumnTabs(columns, axis, filters.keys, { if (typing) finishInput(); selected = it }) { next ->
            prefs.edit { putString(COLUMN_PREF, next.encode()) }
            layout = next
            selected = null
        }
        Row(Modifier.fillMaxWidth().padding(start = 8.dp, top = 3.dp, bottom = 6.dp),
            verticalAlignment = Alignment.CenterVertically) {
            PickerSearch(query, { query = it }, finishInput, Modifier.weight(1f))
            Text("${shelf.shown.size} 道", Modifier.padding(horizontal = 8.dp)
                .semantics { liveRegion = LiveRegionMode.Polite },
                color = Pantry.ink, fontSize = 14.sp, fontWeight = FontWeight.Bold)
            if (typing) PantryLink("完成", color = Pantry.jade, action = finishInput)
            else {
                PantryLink("管理标签", color = Pantry.jade, action = manage)
                PickerGridToggle(grid) { grid = !grid }
            }
        }
        PantryRule()
        if (filters.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Row(Modifier.weight(1f).horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    filters.forEach { (key, tag) ->
                        val text = columns.visible.getValue(key).choices.getValue(tag)
                        Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClickLabel = "移除筛选") {
                            filter(filters - key)
                        }, contentAlignment = Alignment.Center) {
                            Row(Modifier.background(Pantry.wash, RoundedCornerShape(8.dp)).padding(8.dp, 5.dp),
                                verticalAlignment = Alignment.CenterVertically) {
                                Text(text, Modifier.widthIn(max = 150.dp), maxLines = 1, overflow = TextOverflow.Ellipsis,
                                    color = Pantry.seal, fontSize = 14.sp)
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
            if (columns.visible.isNotEmpty()) key(axis) {
                LazyColumn(Modifier.fillMaxWidth(.25f).fillMaxHeight().background(Pantry.soft)
                    .selectableGroup(), contentPadding = PaddingValues(vertical = 5.dp)) {
                    fun apply(tag: String?) {
                        if (typing) finishInput()
                        filter(if (tag == null) filters - axis else filters + (axis to tag))
                    }
                    item { PickerLabel("全部", shelf.count(null), axis !in filters, true) { apply(null) } }
                    items(choices.size, key = { choices[it].first }) { index ->
                        val (tag, text) = choices[index]
                        val count = shelf.count(tag)
                        PickerLabel(text, count, filters[axis] == tag, count != 0) { apply(tag) }
                    }
                }
            }
            Column(Modifier.weight(1f)) {
                if (shelf.shown.isEmpty()) {
                    Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(vertical = 18.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        val message = when {
                            query.isNotBlank() -> "没搜到符合条件的菜"
                            filters.isNotEmpty() -> "没有符合条件的菜"
                            else -> "点「添加菜品」，添第一道菜"
                        }
                        Text(message, color = Pantry.hint, fontSize = 15.sp)
                        if (query.isNotBlank()) PantryLink("清除搜索") { query = ""; finishInput() }
                        else if (filters.isNotEmpty()) PantryLink("清除筛选") { filter(emptyMap()) }
                    }
                } else key(axis, filters, grid) {
                    val scroll = rememberLazyGridState()
                    LaunchedEffect(query) { scroll.scrollToItem(0) }
                    LazyVerticalGrid(GridCells.Fixed(if (grid) 2 else 1), Modifier.fillMaxSize(), state = scroll,
                        contentPadding = PaddingValues(start = 9.dp, end = 9.dp, bottom = 12.dp),
                        horizontalArrangement = Arrangement.spacedBy(9.dp),
                        verticalArrangement = Arrangement.spacedBy(if (grid) 9.dp else 0.dp)) {
                        items(shelf.shown, key = { it.id }) { dish ->
                            val sameName = occurrences.getValue(dish.name) > 1
                            val preview = remember(columns, dish, filters, query) { columns.preview(dish, filters, query) }
                            val face = preview?.face ?: dish
                            val caption = library.pickerCaption(dish, sameName, columns, tab, filters, preview)
                            val inspect = if (face.foodId == null) null else ({
                                if (typing) finishInput()
                                inspecting = dish.id
                            })
                            PickerItem(face, caption, dish.id in picked, grid, inspect) {
                                if (typing) finishInput()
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
private fun PickerGridToggle(grid: Boolean, change: () -> Unit) {
    Box(Modifier.size(48.dp).clickable(role = Role.Button, onClick = change)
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
        Column(Modifier.padding(6.dp).clearAndSetSemantics {}, horizontalAlignment = Alignment.CenterHorizontally) {
            Text(label, fontSize = 14.sp, color = color, maxLines = 3, overflow = TextOverflow.Ellipsis,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Normal, textAlign = TextAlign.Center)
            Text("$count", color = color, fontSize = 13.sp)
        }
        if (selected) Box(Modifier.align(Alignment.CenterStart).size(4.dp, 21.dp)
            .background(color, RoundedCornerShape(topEnd = 3.dp, bottomEnd = 3.dp)))
    }
}

@Composable
private fun PickerItem(
    dish: MenuDish, caption: String, checked: Boolean, grid: Boolean,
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
                PickerImage(dish, Modifier.fillMaxWidth().height(74.dp))
                Text(dish.name, color = Pantry.ink, fontWeight = FontWeight.SemiBold, fontSize = 14.sp,
                    textAlign = TextAlign.Center, maxLines = 2, overflow = TextOverflow.Ellipsis)
                if (inspect != null) SourceLink(caption, inspect)
                else if (dish.variants.isNotEmpty() || dish.priceFen != null)
                    Text(caption, color = Pantry.hint, fontSize = 13.sp, lineHeight = 18.sp,
                        textAlign = TextAlign.Center, maxLines = 3, overflow = TextOverflow.Ellipsis)
            }
            Box(Modifier.align(Alignment.TopEnd)) { PickerCheck(checked) }
        }
    } else {
        Column {
            PantryRule()
            Row(control.heightIn(min = 84.dp).padding(vertical = 6.dp, horizontal = 4.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                PickerImage(dish, Modifier.fillMaxWidth(.33f).aspectRatio(192f / 152f))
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
    Box(Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)
        .clickable(role = Role.Button, onClickLabel = "查看图鉴和来源", onClick = inspect),
        contentAlignment = Alignment.CenterStart) {
        Text("$caption ›", color = Pantry.jade, fontSize = 14.sp, lineHeight = 19.sp,
            maxLines = 3, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
private fun PackageDescription(food: PackFood) {
    val aliases = food.aliases.distinct() - food.name
    if (aliases.isNotEmpty()) Text("也叫 " + aliases.joinToString("、"),
        Modifier.padding(top = 4.dp), color = Pantry.hint, fontSize = 15.sp)
    food.description?.takeIf { it.isNotBlank() }?.let {
        Text(it, Modifier.padding(vertical = 8.dp), color = Pantry.ink, fontSize = 16.sp, lineHeight = 24.sp)
    }
}

@Composable
private fun FoodOrigin(
    dish: MenuDish, variant: DishVariant?, library: PackLibrary, columns: PickerColumns, close: () -> Unit,
) {
    val id = dish.foodId ?: return
    val origins = remember(library, id) { library.origins(id) }
    val food = library.foods[id]
    val candidate = columns.isCandidate(dish)
    Sheet("餐品图鉴", close, { PantryButton("返回选菜", Modifier.fillMaxWidth(), primary = true, action = close) }) {
        if (origins.keys.any { it.endsWith("/model.tray") || it.endsWith("/preview.webp") }) {
            PickerImage(dish, Modifier.align(Alignment.CenterHorizontally).size(158.dp))
        }
        Text(dish.name, style = ink(21, Pantry.ink))
        if (candidate && food != null) PackageDescription(food)
        for (tab in columns.all.values) {
            val tags = tab.values(dish, variant).filterNot { it == UNTAGGED }.mapNotNull { tab.choices[it] }
            if (tags.isNotEmpty()) Text(tab.label + " · " + tags.joinToString("、"),
                Modifier.padding(top = 4.dp), color = Pantry.jade, fontSize = 15.sp, lineHeight = 22.sp)
        }
        Text(if (candidate) "餐品来源" else "外观来源", Modifier.padding(top = 16.dp).semantics { heading() },
            style = ink(17, Pantry.ink))
        if (!candidate && food != null) {
            Text(food.name, Modifier.padding(top = 6.dp), color = Pantry.ink, fontSize = 16.sp)
            PackageDescription(food)
        }
        Text(id, Modifier.padding(vertical = 6.dp), color = Pantry.seal, fontSize = 15.sp)
        if (!library.defines(id)) {
            Text("缺少餐品，暂用菜名签。在「设置 → 资源包」补齐并启用后会自动恢复。", color = Pantry.ink, fontSize = 16.sp)
            dish.reference?.let { last ->
                last.source?.let { PackAddress(it, showName = true) }
                if (last.tags.isNotEmpty()) {
                    val tags = last.tags.joinToString("、", limit = 8, truncated = "…") { "${it.facetName} · ${it.name}" }
                    Text("上次的餐品标签：$tags", color = Pantry.hint, fontSize = 15.sp)
                }
            }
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
internal fun PickerImage(dish: MenuDish, modifier: Modifier) {
    val context = LocalContext.current.applicationContext
    val photo = dish.photo
    val library = LocalPackLibrary.current
    val directory = dish.foodId?.let(::foodDirectory)
    val model = directory != null && library.provider(directory + "model.tray") != null
    val fromPack = model || directory != null && library.provider(directory + "preview.webp") != null
    key(library, photo, dish.foodId) {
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
            Text(dish.pickerFace, Modifier.rotate(-4f)
                .background(Color(0xffe8c995), RoundedCornerShape(6.dp))
                .border(1.5.dp, Pantry.jade, RoundedCornerShape(6.dp)).padding(6.dp)
                .clearAndSetSemantics {}, style = ink(14, Pantry.jade))
        }
    }
}
