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
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
private fun RowScope.DishPriceField(
    label: String, text: String, invalid: Boolean, hint: String, update: (String) -> Unit,
) {
    val focus = LocalFocusManager.current
    val shape = RoundedCornerShape(11.dp)
    Text(label, style = ink(15, Pantry.ink))
    BasicTextField(text, update, singleLine = true, textStyle = ink(17, Pantry.ink),
        cursorBrush = SolidColor(Pantry.seal),
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal, imeAction = ImeAction.Done),
        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
        modifier = Modifier.weight(1f).heightIn(min = 48.dp)
            .background(Color(0xfffffefa), shape).border(1.dp, if (invalid) Pantry.red else Pantry.edge, shape)
            .semantics {
                contentDescription = "$label，单位元"
                if (invalid) error("请填非负金额，最多两位小数")
            }.padding(horizontal = 10.dp, vertical = 8.dp),
        decorationBox = { editor ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                    if (text.isEmpty()) Text(hint, color = Pantry.hint, fontSize = 14.sp, maxLines = 1,
                        overflow = TextOverflow.Ellipsis)
                    editor()
                }
                Text("元", Modifier.padding(start = 4.dp), color = Pantry.hint, fontSize = 14.sp)
            }
        })
}

private fun VariantAppearance?.label(library: PackLibrary) = when {
    this == null -> "沿用单品外观"
    photo != null -> "我的照片"
    foodId != null -> library.foods[foodId]?.name ?: "缺包，暂用菜名签"
    else -> "菜名签"
}

@Composable
private fun VariantStar(number: Int, selected: Boolean, withText: Boolean = false, toggle: () -> Unit) {
    val action = if (selected) "取消默认" else "设为默认"
    Box(Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)
        .toggleable(selected, role = Role.Checkbox) { toggle() }
        .semantics { contentDescription = "规格 $number，$action" },
        contentAlignment = Alignment.Center) {
        Row(Modifier.clearAndSetSemantics {}, verticalAlignment = Alignment.CenterVertically) {
            Text(if (selected) "★" else "☆", color = if (selected) Pantry.seal else Pantry.hint, fontSize = 24.sp)
            if (withText) Text(action, Modifier.padding(start = 4.dp), color = Pantry.jade, fontSize = 14.sp)
        }
    }
}

@Composable
internal fun DishPriceAndVariants(
    draft: EditBasket, input: DishInput, change: (EditBasket) -> Unit, edit: (String) -> Unit,
) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalAlignment = Alignment.CenterVertically) {
        DishPriceField("每份统一价", input.priceText(), input.invalidPrice(), "选填") {
            change(draft.typeDishPrice(it))
        }
        PantryLink("＋ 添加规格", Pantry.jade) {
            val next = draft.addVariant()
            change(next)
            edit(next.inputDish().variants.last().id)
        }
    }
    val dish = input.dish
    if (dish.variants.isEmpty()) return
    val library = LocalPackLibrary.current
    val options = remember(draft.menu, dish) { draft.menu.optionsFor(dish) }
    Text("点 ☆ 设为默认，未指定规格时就选它。", Modifier.padding(vertical = 8.dp),
        color = Pantry.hint, fontSize = 14.sp)
    val shape = RoundedCornerShape(12.dp)
    Column(Modifier.fillMaxWidth().clip(shape).border(1.dp, Pantry.edge, shape)) {
        options.forEachIndexed { index, option ->
            val row = requireNotNull(option.variant)
            val star = row.id == dish.defaultVariantId
            if (index > 0) PantryRule()
            Row(Modifier.fillMaxWidth().background(if (star) Pantry.soft else Pantry.paper),
                verticalAlignment = Alignment.CenterVertically) {
                VariantStar(index + 1, star) { change(draft.toggleDefaultVariant(row.id)) }
                Row(Modifier.weight(1f).heightIn(min = 62.dp)
                    .clickable(role = Role.Button, onClickLabel = "编辑规格 ${index + 1}") { edit(row.id) }
                    .padding(vertical = 8.dp, horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        val title = option.label.orEmpty().ifBlank { "规格 ${index + 1} · 请选择标签" }
                        Text(title, style = ink(16, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
                        val price = when {
                            input.invalidPrice(row.id) -> "价格待修改"
                            row.priceFen != null -> if (row.priceFen == 0L) "免费" else formatFen(row.priceFen)
                            input.invalidPrice() -> "统一价待修改"
                            dish.priceFen != null -> "沿用 " + formatFen(dish.priceFen)
                            else -> "未标价"
                        }
                        Text(price + " · " + row.appearance.label(library), Modifier.padding(top = 2.dp),
                            color = Pantry.hint, fontSize = 14.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    }
                    Box(Modifier.padding(horizontal = 8.dp).rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 15.dp) }
                }
            }
        }
    }
}

/** 编辑的每一步都留在菜品草稿。只有整道菜通过校验、加入菜单后，这些规格才参与抽取。 */
@Composable
internal fun DishVariantEditor(
    draft: EditBasket, input: DishInput, row: DishVariant, change: (EditBasket) -> Unit,
    choose: () -> Unit, manage: () -> Unit, close: () -> Unit,
) = key(row.id) {
    val menu = draft.menu
    val dish = input.dish
    val library = LocalPackLibrary.current
    val number = dish.variants.indexOf(row) + 1
    val option = remember(menu, dish, number) { menu.optionsFor(dish)[number - 1] }
    val duplicate = dish.variants.indexOfFirst { it.id != row.id && it.tagIds == row.tagIds }
    val issue = when {
        input.invalidPrice(row.id) -> "价格无效或过大，请填非负金额，最多两位小数"
        row.tagIds.isEmpty() -> null
        duplicate >= 0 -> "和规格 ${duplicate + 1} 的标签相同，请换一组"
        else -> menu.variantError(dish.copy(variants = listOf(row), defaultVariantId = null))
    }
    var deleting by rememberSaveable { mutableStateOf(false) }
    Sheet("规格 $number", close, {
        if (deleting) Text("要删除这个规格吗？", style = ink(16, Pantry.seal))
        else if (issue != null) PantryError(issue)
        else Text(option.label.orEmpty().ifBlank { "至少选一个标签，例如「冰、无糖」" },
            Modifier.padding(bottom = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
            maxLines = 2, overflow = TextOverflow.Ellipsis, color = Pantry.jade, fontSize = 15.sp)
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            if (deleting) {
                PantryLink("取消", Pantry.hint) { deleting = false }
                PantryButton("确定删除", Modifier.weight(1f), primary = true) {
                    change(draft.removeVariant(row.id))
                    close()
                }
            } else {
                PantryLink("删除规格") { deleting = true }
                PantryButton("完成", Modifier.weight(1f), primary = true,
                    enabled = row.tagIds.isNotEmpty() && issue == null, action = close)
            }
        }
    }) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically) {
            val hint = dish.priceFen?.let { "沿用 " + fenInput(it) } ?: "选填"
            DishPriceField("规格价", input.priceText(row.id), input.invalidPrice(row.id), hint) {
                change(draft.typeDishPrice(it, row.id))
            }
            VariantStar(number, dish.defaultVariantId == row.id, withText = true) {
                change(draft.toggleDefaultVariant(row.id))
            }
        }
        Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = choose).padding(vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically) {
            val face = dish.copy(model = option.model, foodId = option.foodId, photo = option.photo)
            PickerImage(face, Modifier.size(54.dp))
            Text(row.appearance.label(library), Modifier.weight(1f).padding(horizontal = 8.dp),
                color = Pantry.ink, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text("换外观", Modifier.padding(horizontal = 6.dp), color = Pantry.jade, fontSize = 14.sp)
        }
        PantryRule()
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text("规格标签", Modifier.weight(1f).semantics { heading() }, style = ink(16, Pantry.ink))
            PantryLink("管理标签", Pantry.jade, manage)
        }
        VariantTags(menu, row) { group, tag -> change(draft.toggleVariantTag(row.id, group, tag)) }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun VariantTags(menu: MealMenu, row: DishVariant, pick: (String, String) -> Unit) {
    val groups = remember(menu) { menu.editorGroups().filter { it.enabled } }
    var query by rememberSaveable { mutableStateOf("") }
    TagSearch("搜索标签或组名", query) { query = it }
    val term = query.trim()
    var found = false
    for (group in groups) key(group.id) {
        val tags = group.tags.filter { (id, name) -> id != UNGROUPED &&
            (group.name.contains(term, true) || name.contains(term, true)) }
        if (tags.isNotEmpty()) {
            found = true
            var limit by remember(term) { mutableIntStateOf(8) }
            Text(group.name + if (group.single) " · 单选" else "", Modifier.padding(top = 10.dp),
                style = ink(15, Pantry.ink))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                tags.entries.forEachIndexed { index, (id, name) ->
                    if (index < limit || id in row.tagIds) {
                        val extra = group.id == PickerAxis.GROUP.id && menu.categories.none { it.id == id }
                        PantryTag(if (extra) "＋$name" else name, id in row.tagIds) { pick(group.id, id) }
                    }
                }
                if (tags.size > limit) PantryLink("更多 · 共 ${tags.size} 个", Pantry.jade) { limit += 24 }
            }
        }
    }
    if (!found) SettingNote(if (term.isEmpty()) "请在「管理标签」里新建或启用标签组"
        else "没找到匹配的标签，试试其他词或在「管理标签」里新建", Modifier.padding(vertical = 12.dp))
}
