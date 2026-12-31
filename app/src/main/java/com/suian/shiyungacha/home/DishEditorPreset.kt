package com.suian.shiyungacha

/** 照片和菜名签都不借用库外观。预设来源独立于外观，换图不清掉已套用的属性。 */
private fun MenuDish.appearance(library: PackLibrary, food: String?, picture: String?) =
    copy(foodId = food, photo = picture, model = null, packName = null, packCategories = null,
        reference = presetReference(), adoption = adoption ?: DishAdoption()).rememberSource(library)

internal fun EditBasket.useCard(library: PackLibrary, photo: String? = null): EditBasket {
    val input = dishInput()
    return storeInput(input.copy(dish = input.dish.appearance(library, null, photo)))
}

internal fun EditBasket.useAppearance(foodId: String, library: PackLibrary, fill: Boolean = true): EditBasket {
    if (!library.defines(foodId)) return this
    val input = dishInput()
    val changed = input.copy(dish = input.dish.appearance(library, foodId, null))
    if (!fill || editingId != null || input.copied) return storeInput(changed)
    val values = library.presetValues(foodId)
    // 前一外观带入的扩展标签，下一份预设没有时也要清理。主动清空过的字段始终不回填。
    val previous = input.dish.adoption?.baseline.orEmpty()
    val keys = (values.keys + previous.keys) - input.touched
    return adopt(changed, library, values, keys, automatic = true)
}

internal fun EditBasket.applyDishPreset(library: PackLibrary, selected: Set<String>): EditBasket {
    val input = dishInput()
    val id = input.dish.foodId ?: return this
    val values = library.presetValues(id)
    return adopt(input, library, values, selected.intersect(values.keys), automatic = false)
}

private fun EditBasket.adopt(
    input: DishInput, library: PackLibrary, values: Map<String, Set<String>>,
    keys: Set<String>, automatic: Boolean,
): EditBasket {
    val dish = input.dish
    val source = dish.foodId ?: return this
    val old = dish.adoption ?: DishAdoption()
    val enabled = menu.tagFacets().filter { it.enabled }.mapTo(mutableSetOf("name")) { it.id }
    val selected = keys.filterTo(linkedSetOf()) { key ->
        val after = values[key].orEmpty()
        key in enabled && menu.presetBlock(key, after) == null &&
            (automatic || key != "name" || !menu.hasDishName(after.single(), editingId))
    }
    if (selected.isEmpty() || automatic && selected.all { values[it].isNullOrEmpty() } && old.source == null)
        return if (automatic) storeInput(input) else this

    val changes = selected.associateWith { values[it].orEmpty() }
    val (nextMenu, updated) = menu.applyPresetFields(dish, changes, selected)
    val baseline = if (old.source == source) old.baseline + changes else values
    val personal = if (old.source == source) old.personal else old.personal + input.touched + values.keys
    val adoption = DishAdoption(source, baseline, personal - selected)
    val result = updated.copy(adoption = adoption,
        packName = updated.name.takeIf { "name" !in adoption.personal },
        packCategories = baseline[PickerAxis.GROUP.id], reference = null).rememberSource(library)
    return copy(menu = nextMenu).storeInput(input.copy(dish = result,
        touched = if (automatic) input.touched else input.touched + selected))
}

internal data class DishPresetOption(
    val key: String, val label: String, val before: String, val after: String, val problem: String?,
)

/** 用名称展示差异，按 ID 修改标签；组内名称相同也不能误改另一个标签。 */
internal fun EditBasket.presetOptions(library: PackLibrary): List<DishPresetOption> {
    val dish = inputDish()
    val values = library.presetValues(dish.foodId ?: return emptyList())
    val ids = menu.tagsOf(dish)
    val options = mutableListOf<DishPresetOption>()
    val name = values["name"]?.singleOrNull() ?: return emptyList()
    if (dish.name != name) options.add(DishPresetOption("name", "菜名", dish.name.ifBlank { "未填写" }, name,
        if (menu.hasDishName(name, editingId)) "菜单里已有同名菜" else null))
    for (facet in menu.tagFacets()) {
        if (!facet.enabled) continue
        val after = values[facet.id] ?: continue
        val group = facet.id == PickerAxis.GROUP.id
        val current = facet.tags.keys.intersect(ids) - UNGROUPED
        val before = if (group) current.mapTo(linkedSetOf()) { facet.tags.getValue(it) } else current
        if (before == after) continue
        fun show(tags: Set<String>) = tags.joinToString("、") { if (group) it else facet.tags[it] ?: it }
            .ifEmpty { if (group) UNGROUPED else UNTAGGED }
        options.add(DishPresetOption(facet.id, facet.name, show(before), show(after),
            menu.presetBlock(facet.id, after)))
    }
    return options
}
