package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

private const val LOOSE = "pantry.loose."
private const val INPUT = "pantry.input"
private const val UNFINISHED = "pantry.unfinished"

/** 菜品由 MenuCodec 统一读写。仅草稿保留「复制」、已触碰字段与未输入完的金额。
 * 手动套用预设也算触碰，但不是自定义：再换外观时要保留，日后仍能收到预设更新。 */
internal data class DishInput(
    val dish: MenuDish, val copied: Boolean = false, val touched: Set<String> = emptySet(),
    // 统一价的键为空串，其余按规格 ID 保存，删改其他行不会错位。
    val priceTexts: Map<String, String> = emptyMap(),
) {
    fun matchesSaved(menu: MealMenu) = priceTexts.isEmpty() && dish in menu.dishes

    fun pack() = MenuCodec.dish(dish).apply {
        if (copied) put("copied", true)
        if (touched.isNotEmpty()) put("touched", JSONArray(touched))
        if (priceTexts.isNotEmpty()) put("priceTexts", JSONObject(priceTexts))
    }.toString()
}

private fun unpack(data: String, id: String? = null): DishInput {
    val row = JSONObject(data)
    // 早期草稿只在键或 editingId 中存单品 ID，分类字段当时叫 groups。
    if (id != null || !row.has("id")) row.put("id", id.orEmpty())
    if (!row.has("categories") && row.has("groups")) row.put("categories", row.getJSONArray("groups"))
    val keys = row.optJSONArray("touched")
    val touched = if (keys == null) emptySet() else (0 until keys.length()).mapTo(linkedSetOf()) { keys.getString(it) }
    val prices = row.optJSONObject("priceTexts")?.let { raw ->
        raw.keys().asSequence().associateWith { raw.getString(it) }
    }
    return DishInput(MenuCodec.dish(row), row.optBoolean("copied"), touched, prices.orEmpty())
}

internal fun EditBasket.looseDishes() = fields.filterKeys { it.startsWith(LOOSE) }
    .map { (key, data) -> unpack(data, key.removePrefix(LOOSE)).dish }

internal val EditBasket.hasInput get() = writing.isNotEmpty() || editingId != null || INPUT in fields

private fun MealMenu.changedFields(before: MenuDish, after: MenuDish): Set<String> = buildSet {
    if (after.name != before.name) add("name")
    val previous = tagsOf(before)
    val next = tagsOf(after)
    for (facet in tagFacets()) {
        if (facet.tags.keys.any { (it in previous) != (it in next) }) add(facet.id)
    }
    addAll(after.adoption?.personal.orEmpty() - before.adoption?.personal.orEmpty())
}

internal fun EditBasket.dishInput(): DishInput {
    val data = fields[INPUT] ?: return DishInput(MenuDish("", writing, adoption = DishAdoption()),
        touched = if (writing.isEmpty()) emptySet() else setOf("name"))
    val row = unpack(data, editingId.orEmpty())
    val dish = row.dish.copy(name = writing)
    // 旧版未完成的手写行没有触碰记录，已经填入的内容仍归用户，不能被首次选图覆盖。
    val touched = if (editingId == null && dish.adoption == null)
        row.touched + menu.changedFields(MenuDish("", ""), dish) else row.touched
    return row.copy(dish = dish, touched = touched)
}

internal fun EditBasket.inputDish(): MenuDish = dishInput().dish

internal fun EditBasket.storeInput(row: DishInput): EditBasket =
    copy(editingId = row.dish.id.ifEmpty { null }, writing = row.dish.name,
        fields = fields + (INPUT to row.copy(dish = row.dish.copy(name = "")).pack()))

private fun String.isPending() = this == UNFINISHED || startsWith("$UNFINISHED.")

// 返回保留草稿。打开另一道或复制时先收好没写完的行，取消和提交都能回到上一行。
private fun EditBasket.pending() = fields.filterKeys { it.isPending() }.entries
    .sortedBy { it.key.substringAfterLast('.').toIntOrNull() ?: 0 }.map { unpack(it.value) }
    .filter { row -> row.dish.id.isEmpty() || menu.dishes.any { it.id == row.dish.id } }.toMutableList()

private fun EditBasket.withPending(rows: List<DishInput>) =
    copy(editingId = null, writing = "", fields = buildMap {
        putAll(fields.filterKeys { it != INPUT && !it.isPending() })
        rows.forEachIndexed { i, row -> put(if (i == 0) UNFINISHED else "$UNFINISHED.$i", row.pack()) }
    })

private fun EditBasket.startInput(row: DishInput): EditBasket {
    val waiting = pending()
    val restored = waiting.find { !row.copied && it.dish.id == row.dish.id }
    if (restored != null) waiting.remove(restored)
    if (hasInput) {
        val current = dishInput()
        if (!current.matchesSaved(menu)) waiting.add(current)
    }
    return withPending(waiting).storeInput(restored ?: row)
}

internal fun EditBasket.clearInput(): EditBasket {
    val waiting = pending()
    val previous = waiting.removeLastOrNull()
    val cleared = withPending(waiting)
    return if (previous == null) cleared else cleared.storeInput(previous)
}

internal fun EditBasket.copyDish(dish: MenuDish) = copyDish(DishInput(dish))

internal fun EditBasket.copyDish(input: DishInput): EditBasket {
    val dish = input.dish
    val ids = dish.variants.associate { it.id to UUID.randomUUID().toString() }
    val copy = dish.copy(id = "", adoption = dish.adoption ?: DishAdoption(),
        variants = dish.variants.map { it.copy(id = ids.getValue(it.id)) },
        defaultVariantId = dish.defaultVariantId?.let(ids::get))
    return startInput(DishInput(copy, copied = true,
        priceTexts = input.priceTexts.mapKeys { (id, _) -> ids[id] ?: id }))
}

internal fun EditBasket.writeDish(dish: MenuDish): EditBasket {
    if (dish.id.isNotEmpty() && editingId != dish.id) return startInput(DishInput(dish))
    val current = dishInput()
    return storeInput(current.copy(dish = dish, touched = current.touched + menu.changedFields(current.dish, dish)))
}

private fun MenuDish.ownName(value: String): MenuDish =
    copy(name = value, packName = null, adoption = adoption?.let {
        if (it.source == null) it else it.copy(personal = it.personal + "name")
    })

internal fun EditBasket.typeDishName(value: String): EditBasket {
    val input = dishInput()
    return storeInput(input.copy(dish = input.dish.ownName(value.singleLineName()), touched = input.touched + "name"))
}

private fun EditBasket.storedInput(key: String, value: String) = when {
    key == INPUT -> dishInput()
    key.isPending() -> unpack(value)
    key.startsWith(LOOSE) -> unpack(value, key.removePrefix(LOOSE))
    else -> null
}

/** 只转换草稿中三处暂存的菜，不碰已选列表、当前输入文字及其他编辑状态。 */
internal fun EditBasket.mapStoredDishes(transform: (MenuDish) -> MenuDish): EditBasket =
    mapStoredDishes(emptySet(), transform)

/** 明确批改过统一价时，即使新旧值都是 null，也要用这次操作替代没输完的金额。 */
internal fun EditBasket.mapStoredDishes(repriced: Set<String>, transform: (MenuDish) -> MenuDish): EditBasket =
    copy(fields = fields.mapValues { (key, value) ->
        val row = storedInput(key, value) ?: return@mapValues value
        val next = transform(row.dish)
        val prices = if (row.dish.id in repriced || next.priceFen != row.dish.priceFen)
            row.priceTexts - "" else row.priceTexts
        if (next == row.dish && prices == row.priceTexts) return@mapValues value
        // 标签管理也能改动未提交的新菜。与页内操作一样，清空或替换的字段不能被下个外观回填。
        val touched = if (row.dish.id.isEmpty()) row.touched + menu.changedFields(row.dish, next) else row.touched
        row.copy(dish = if (key == INPUT) next.copy(name = "") else next, touched = touched, priceTexts = prices).pack()
    })

internal fun EditBasket.followPacks(library: PackLibrary): EditBasket =
    copy(menu = menu.followPacks(library)).mapStoredDishes { it.followPacks(library) }

/** 货架的临时键不能作为新单品的长期身份。仅重新勾选本次取消的菜才沿用原 ID。 */
internal fun EditBasket.pickDish(dish: MenuDish, library: PackLibrary, newName: String = dish.name): EditBasket? {
    if (menu.dishes.any { it.id == dish.id }) return toggleDish(dish)
    val name = newName.singleLineName().trim()
    if (!name.hasVisibleName() || menu.hasDishName(name)) return null
    val loose = fields[LOOSE + dish.id]
    val (updated, local) = if (loose != null) menu to unpack(loose, dish.id).dish else {
        // 浏览目录只预览已有类别；明确加入才补齐这道菜的类别，不回填用户曾删掉的归类。
        val fresh = dish.copy(id = UUID.randomUUID().toString())
        val categories = PickerAxis.GROUP.id
        val values = fresh.adoption?.baseline.orEmpty()
        if (categories in values) menu.applyPresetFields(fresh, values, setOf(categories)) else menu to fresh
    }
    val named = if (local.name == name) local else local.ownName(name)
    return copy(menu = updated).toggleDish(named.rememberSource(library))
}

internal fun EditBasket.toggleDish(dish: MenuDish): EditBasket {
    val old = menu.dishes.find { it.id == dish.id }
    if (old == null && menu.hasDishName(dish.name)) return this
    val key = LOOSE + dish.id
    val updated = if (old == null) copy(menu = menu.copy(dishes = menu.dishes + dish), fields = fields - key)
        else copy(menu = menu.copy(dishes = menu.dishes - old), fields = fields + (key to DishInput(old).pack()))
    return if (editingId == dish.id) updated.clearInput().copy(allowRepeat = false)
        else updated.copy(allowRepeat = false)
}

internal fun EditBasket.acceptDish(): EditBasket? = acceptDish(null)

internal fun EditBasket.acceptDish(library: PackLibrary?, another: Boolean = false): EditBasket? {
    val row = dishInput()
    if (row.formError(menu) != null) return null
    val input = row.dish
    val name = input.name.singleLineName().trim()
    if (!name.hasVisibleName() || menu.hasDishName(name, editingId)) return null
    val old = menu.dishes.find { it.id == editingId }
    if (editingId != null && old == null) return null
    var accepted = input.copy(id = old?.id ?: UUID.randomUUID().toString(), name = name,
        packName = input.packName?.takeIf { it == name })
    // 编辑中可能刚补过包。仅同一外观和预设可沿用已刷新线索，换了外观不能带回旧引用。
    if (old != null && old.foodId != null && old.foodId == input.foodId &&
        (input.adoption == null || old.adoption?.source == input.adoption.source)) {
        accepted = accepted.copy(reference = old.reference ?: input.reference,
            adoption = input.adoption ?: old.adoption,
            packCategories = old.packCategories ?: input.packCategories ?: MenuDish.NAME_ONLY.takeIf { old.name != name })
    }
    val preset = accepted.adoption
    if (preset?.source == null && (old == null || preset != null))
        accepted = accepted.copy(adoption = DishAdoption(), packName = null, packCategories = null)
    if (preset?.source != null && name != old?.name && name != preset.baseline["name"]?.singleOrNull())
        accepted = accepted.ownName(name)
    if (library != null) accepted = accepted.rememberSource(library)
    val dishes = if (old == null) menu.dishes + accepted else menu.dishes.map { if (it.id == old.id) accepted else it }
    val next = if (another) copy(editingId = null, writing = "", fields = fields - INPUT) else clearInput()
    return next.copy(menu = menu.copy(dishes = dishes), allowRepeat = false)
}

internal const val CURRENT_PLAN = -1

internal fun EditBasket.references(id: String) = buildMap {
    if (id in plan.counts && id !in plan.parts) put(CURRENT_PLAN, plan)
    menu.presets.forEachIndexed { index, preset ->
        if (id in preset.counts && id !in preset.parts) put(index, preset)
    }
}

/** choices 缺行是尚未决定；显式 null 才是移除。修正全部引用后一次交回草稿。 */
internal fun EditBasket.removeCategory(id: String, choices: Map<Int, String?>): EditBasket? {
    if (id == UNGROUPED || menu.categories.none { it.id == id }) return null
    fun inVariant(dish: MenuDish) = dish.variants.any { id in it.tagIds }
    if (menu.dishes.any(::inVariant) ||
        fields.any { (key, value) -> storedInput(key, value)?.dish?.let(::inVariant) == true }) return null
    // 旧的份数迁移不能表达标签条件的替换，必须先在搭配中解除引用。
    if ((menu.presets + plan).any { id in it.whole.refs || it.parts.values.any { rule -> id in rule.refs } })
        return null
    val remaining = menu.categories.filterNot { it.id == id }
    if (references(id).any { (index, before) ->
        index !in choices || choices[index]?.let { dest -> dest in before.parts || remaining.none { it.id == dest } } == true
    }) return null
    fun adjust(index: Int, before: Combination): Combination {
        if (id in before.parts) return before
        val n = before.counts[id] ?: return before
        val counts = before.counts.toMutableMap()
        counts.remove(id)
        choices[index]?.let { dest -> counts[dest] = counts.getOrDefault(dest, 0) + n }
        return before.copy(counts = counts)
    }
    val presets = menu.presets.mapIndexedNotNull { index, preset ->
        adjust(index, preset).takeUnless { id in preset.counts && it.counts.isEmpty() }
    }
    val current = adjust(CURRENT_PLAN, plan)
    val adjusted = if (current in presets) current else current.copy(name = "")
    val selected = menu.selected?.takeIf { name -> presets.any { it.name == name } }
    fun strip(dish: MenuDish) = dish.copy(groups = dish.groups - id)
    val next = menu.copy(categories = remaining, dishes = menu.dishes.map(::strip),
        presets = presets, selected = selected)
    return copy(menu = next, plan = adjusted, allowRepeat = false).mapStoredDishes(::strip)
}

internal fun MealMenu.renameMenu(value: String, menus: List<MealMenu>): MealMenu? {
    val next = value.singleLineName().trim()
    if (!next.hasVisibleName()) return null
    // 旧版可能已有两套同名菜单，没改名时仍可编辑和保存。
    if (next != name && menus.any { it.id != id && it.meal == meal && it.name == next }) return null
    return copy(name = next)
}

internal fun MealMenu.category(id: String?, value: String): MealMenu? {
    val next = value.singleLineName().trim()
    if (id == UNGROUPED || next == UNGROUPED || !next.hasVisibleName()) return null
    if (categories.any { it.id != id && it.name == next }) return null
    if (id != null) {
        if (categories.none { it.id == id }) return null
        return copy(categories = categories.map { if (it.id == id) it.copy(name = next) else it })
    }
    val shared = facets.find { it.id == PickerAxis.GROUP.id }?.tags?.entries
        ?.find { it.value == next && categories.none { group -> group.id == it.key } }
    val custom = MenuCategory(shared?.key ?: UUID.randomUUID().toString(), next)
    return copy(categories = categories.filterNot { it.id == UNGROUPED } + custom + MenuCategory(UNGROUPED, UNGROUPED))
}
