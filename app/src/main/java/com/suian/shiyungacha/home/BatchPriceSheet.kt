package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private const val PRICE_ERROR = "请填有效的非负金额，最多两位小数"
private fun String.badPrice() = isNotBlank() && parseYuan(this) == null

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun BatchPriceSheet(draft: EditBasket, change: (EditBasket) -> Unit, close: () -> Unit) {
    val menu = draft.menu
    var unpriced by rememberSaveable(menu.id) { mutableStateOf(false) }
    var tags by rememberSaveable(menu.id) { mutableStateOf(emptySet<String>()) }
    var filtering by rememberSaveable(menu.id) { mutableStateOf(false) }
    var inputs by rememberSaveable(menu.id) { mutableStateOf(emptyMap<String, String>()) }
    var filling by rememberSaveable(menu.id) { mutableStateOf(emptySet<String>()) }

    // 按本次打开时的价格筛选，输入第一个数字不会让正在补价的行消失。
    val rows = remember(menu, tags, unpriced) { menu.priceRows(tags, unpriced) }
    val facets = remember(menu) {
        val used = buildSet { menu.dishes.forEach { dish -> menu.optionsFor(dish).forEach { addAll(it.tags) } } }
        menu.tagFacets().filter { it.enabled }.map { group ->
            group.copy(tags = group.tags.filterKeys { it in used })
        }.filter { it.tags.isNotEmpty() }
    }
    var selected by rememberSaveable(menu.id) { mutableStateOf(emptySet<String>()) }
    var limit by rememberSaveable(menu.id, tags, unpriced) { mutableIntStateOf(24) }
    val invalid = inputs.entries.firstOrNull { it.value.badPrice() }
    Sheet("批量标价", close, {
        when {
            menu.dishes.isEmpty() -> PantryButton("知道了", Modifier.fillMaxWidth(), primary = true, action = close)
            selected.isNotEmpty() -> Row(verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                PantryLink("取消选择", Pantry.hint) { selected = emptySet() }
                PantryButton("设同价 · ${selected.size} 道", Modifier.weight(1f), primary = true) { filling = selected }
            }
            // 即使换过筛选，也可以直接定位并改掉有误的输入。
            invalid != null -> SheetActions(close, "修正有误的价格") { filling = setOf(invalid.key) }
            else -> {
                val label = if (inputs.isEmpty()) "应用标价" else "应用标价 · ${inputs.size} 道"
                SheetActions(close, label, inputs.isNotEmpty()) {
                    draft.withBatchPrices(inputs)?.let { change(it); close() }
                }
            }
        }
    }, tally = "${rows.size} 道") {
        if (menu.dishes.isEmpty()) {
            SettingNote("先在菜单里选几道菜，再来标价。")
            return@Sheet
        }
        SettingNote("逐行填每份统一价，或勾选多道设同价。\n填 0 免费，留空清除。已有规格价优先。")
        FlowRow(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            PantryTag("仅未标价", unpriced) { unpriced = !unpriced }
            if (facets.isNotEmpty()) PantryLink("按标签筛选", Pantry.jade) { filtering = true }
            if (rows.isNotEmpty()) {
                val all = rows.all { it.id in selected }
                PantryLink(if (all) "取消选中 ${rows.size} 道" else "全选 ${rows.size} 道", Pantry.jade) {
                    val shown = rows.mapTo(linkedSetOf()) { it.id }
                    selected = if (all) selected - shown else selected + shown
                }
            }
        }
        if (tags.isNotEmpty()) FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            for (group in facets) for ((id, name) in group.tags) {
                if (id in tags) PantryTag("$name ×", true) { tags = tags - id }
            }
        }
        if (rows.isEmpty()) SettingNote(if (unpriced) "这个范围内没有需要补价的菜。" else "没有符合这些标签的菜。",
            Modifier.padding(vertical = 16.dp))
        val fields = remember(rows, limit) { List(minOf(rows.size, limit)) { FocusRequester() } }
        rows.take(limit).forEachIndexed { i, dish ->
            key(dish.id) {
                PantryRule()
                BatchPriceRow(dish, dish.id in selected, inputs[dish.id] ?: fenInput(dish.priceFen),
                    fields[i], fields.getOrNull(i + 1),
                    toggle = { selected = if (it) selected + dish.id else selected - dish.id },
                    update = { inputs = inputs + (dish.id to it) })
            }
        }
        if (rows.size > limit) PantryLink("继续查看 · 还剩 ${rows.size - limit} 道", Pantry.jade) { limit += 24 }
    }
    if (filtering) BatchPriceTags(facets, tags, { filtering = false }) { tags = it; filtering = false }
    if (filling.isNotEmpty()) {
        val targets = menu.dishes.filter { it.id in filling }
        val initial = targets.singleOrNull()?.let { inputs[it.id] ?: fenInput(it.priceFen) }
        BatchPriceFill(targets, initial, { filling = emptySet() }) { price ->
            inputs = inputs + filling.associateWith { price }
            filling = emptySet()
            selected = emptySet()
        }
    }
}

@Composable
private fun BatchPriceRow(
    dish: MenuDish, selected: Boolean, input: String, field: FocusRequester, next: FocusRequester?,
    toggle: (Boolean) -> Unit, update: (String) -> Unit,
) {
    Row(Modifier.fillMaxWidth().padding(vertical = 6.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(Modifier.weight(1f).heightIn(min = 52.dp).toggleable(selected, role = Role.Checkbox, onValueChange = toggle),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Box(Modifier.size(22.dp).border(1.dp, Pantry.jade, CircleShape)
                .background(if (selected) Pantry.jade else Pantry.paper, CircleShape), contentAlignment = Alignment.Center) {
                if (selected) Text("✓", color = Pantry.gilt, fontSize = 15.sp)
            }
            Column {
                Text(dish.name, style = ink(17, Pantry.ink))
                val own = dish.variants.count { it.priceFen != null }
                if (own > 0) SettingNote(if (own == dish.variants.size) "规格已全部标价" else "$own 种规格另有标价")
            }
        }
        BatchPriceField("${dish.name}统一价（元）", input, Modifier.fillMaxWidth(.39f), field, next, update)
    }
    if (input.badPrice()) PantryError(PRICE_ERROR)
}

@Composable
private fun BatchPriceField(
    label: String, input: String, modifier: Modifier, field: FocusRequester, next: FocusRequester?, update: (String) -> Unit,
) {
    val focus = LocalFocusManager.current
    val shape = RoundedCornerShape(10.dp)
    val invalid = input.badPrice()
    BasicTextField(input, update, singleLine = true, textStyle = ink(18, Pantry.ink),
        cursorBrush = SolidColor(Pantry.seal),
        modifier = modifier.heightIn(min = 48.dp).background(Pantry.paper, shape)
            .border(1.dp, if (invalid) Pantry.red else Pantry.edge, shape).focusRequester(field)
            .semantics { contentDescription = label; if (invalid) error(PRICE_ERROR) }.padding(horizontal = 10.dp),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal,
            imeAction = if (next == null) ImeAction.Done else ImeAction.Next),
        keyboardActions = KeyboardActions(onNext = { next?.requestFocus() }, onDone = { focus.clearFocus() }),
        decorationBox = { editor ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("¥ ", color = Pantry.hint, fontSize = 16.sp)
                Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                    if (input.isEmpty()) Text("未填", color = Pantry.hint, fontSize = 14.sp)
                    editor()
                }
            }
        })
}

@Composable
private fun BatchPriceFill(dishes: List<MenuDish>, initial: String?, close: () -> Unit, fill: (String) -> Unit) {
    var price by rememberSaveable { mutableStateOf(initial) }
    val field = remember { FocusRequester() }
    val text = price.orEmpty()
    val invalid = text.badPrice()
    val clearing = price != null && text.isBlank()
    Sheet(if (dishes.size == 1) "设置统一价" else "多道同价", close, {
        SheetActions(close, if (clearing) "清空统一价" else "填入 ${dishes.size} 道", price != null && !invalid) {
            fill(text)
        }
    }) {
        val names = dishes.take(4).joinToString("、") { it.name }
        Text(if (dishes.size > 4) "$names 等 ${dishes.size} 道" else names,
            Modifier.padding(bottom = 12.dp), style = ink(17, Pantry.ink))
        BatchPriceField("每份统一价（元）", text, Modifier.fillMaxWidth(), field, null) { price = it }
        if (invalid) PantryError(PRICE_ERROR)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            PantryTag("设为免费", parseYuan(text) == 0L) { price = "0" }
            PantryTag("清空统一价", clearing) { price = "" }
        }
        LaunchedEffect(Unit) { field.requestFocus() }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun BatchPriceTags(
    facets: List<DishFacet>, tags: Set<String>, close: () -> Unit, apply: (Set<String>) -> Unit,
) {
    var picked by rememberSaveable { mutableStateOf(tags) }
    Sheet("按标签筛选", close, { SheetActions(close, "查看结果") { apply(picked) } }) {
        SettingNote("同一份菜要带有选中的全部标签。")
        if (picked.isNotEmpty()) PantryLink("清空标签", Pantry.jade) { picked = emptySet() }
        for (group in facets) {
            Text(group.name, Modifier.padding(top = 10.dp).semantics { heading() }, style = ink(16, Pantry.ink))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                for ((id, name) in group.tags) PantryTag(name, id in picked) {
                    picked = TagRule(all = picked).toggleCondition(group, id, ConditionMode.ALL).all
                }
            }
        }
    }
}
