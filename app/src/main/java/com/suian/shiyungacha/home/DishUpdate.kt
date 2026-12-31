package com.suian.shiyungacha

/** 资源包用类别原名传建议。出厂类别的 ID 即原名，按它识别个人改名，不另建同名类别。 */
private val shippedCategories = defaultGroups.single { it.id == PickerAxis.GROUP.id }.tags.keys

internal fun MealMenu.presetCategory(name: String): String? {
    if (!explicitFacets || name !in shippedCategories) return name
    return facets.find { it.id == PickerAxis.GROUP.id }?.tags?.get(name)
}

/** 逐项套用与更新使用相同的字段边界。缺失标签不能把整组清空，单选组也不替用户选第一项。 */
internal fun MealMenu.presetBlock(key: String, after: Set<String>, dish: MenuDish? = null): String? {
    if (key == "name") return if (after.size == 1) null else "缺少菜名"
    val facet = tagFacets().find { it.id == key } ?: return "标签组已移除"
    if (!facet.enabled) return "这套菜单未启用该标签组"
    if (facet.single && after.size > 1) return "这是单选组，请在编辑菜品时选一个"
    val category = key == PickerAxis.GROUP.id
    if (category) {
        if (after.any { presetCategory(it) == null }) return "类别已移除"
    } else if (!facet.tags.keys.containsAll(after)) return "标签已移除"
    if (facet.single && dish != null && after.isNotEmpty()) {
        val value = after.single()
        val common = if (category) presetCategory(value) else value
        return facet.singleVariantProblem(dish, common, byName = category)
    }
    return null
}

/** 先返回补齐类别的菜单和独立的一道菜，是否入选、写入来源或保存草稿由调用方决定。 */
internal fun MealMenu.applyPresetFields(
    dish: MenuDish, values: Map<String, Set<String>>, selected: Set<String>,
): Pair<MealMenu, MenuDish> {
    val keys = selected.filter { presetBlock(it, values[it].orEmpty(), dish) == null }
    var menu = this
    var updated = dish
    if ("name" in keys) updated = updated.copy(name = values.getValue("name").single())
    if (PickerAxis.GROUP.id in keys) {
        val wanted = (values[PickerAxis.GROUP.id].orEmpty() - UNGROUPED)
            .mapNotNullTo(linkedSetOf(), ::presetCategory)
        for (name in wanted) {
            if (menu.categories.none { it.name == name }) menu = menu.category(null, name) ?: return this to dish
        }
        updated = updated.copy(groups = menu.categories.filter { it.name in wanted }.mapTo(linkedSetOf()) { it.id })
    }
    val changed = tagFacets().filter { it.id in keys && it.id != PickerAxis.GROUP.id }
    if (changed.isNotEmpty()) {
        val scope = changed.flatMapTo(hashSetOf()) { it.tags.keys }
        val ids = changed.flatMapTo(linkedSetOf()) { values[it.id].orEmpty() }
        val mapped = withTags(dish, ids)
        // 只写所选分栏，未选的个人标签、旧值和缺包字段都原样保留。
        updated = updated.copy(
            flavors = if (PickerAxis.FLAVOR.id in keys) mapped.flavors else dish.flavors,
            methods = if (PickerAxis.METHOD.id in keys) mapped.methods else dish.methods,
            ingredients = if (PickerAxis.INGREDIENT.id in keys) mapped.ingredients else dish.ingredients,
            tagIds = (dish.tagIds - scope) + mapped.tagIds,
        )
    }
    return menu to updated
}

internal data class DishUpdateField(
    val key: String, val before: Set<String>, val current: Set<String>, val after: Set<String>,
    val personal: Boolean, val blocked: String?,
)

internal data class DishUpdate(
    val menu: MealMenu, val dish: MenuDish, val library: PackLibrary,
    val values: Map<String, Set<String>>, val fields: List<DishUpdateField>,
) {
    val defaults = fields.filter { !it.personal && it.blocked == null }.mapTo(linkedSetOf()) { it.key }

    /** 已经和新版相同的字段单独前移基准，避免以后手动改值又看见这次提醒。 */
    fun rememberMatches(): MenuDish {
        val original = requireNotNull(dish.adoption)
        val pending = fields.mapTo(hashSetOf()) { it.key }
        val baseline = values.filterKeys { it !in pending } + original.baseline.filterKeys { it in pending }
        return if (baseline == original.baseline) dish else dish.recordDecision(original.copy(baseline = baseline))
    }

    fun affectedPlans(selected: Set<String>): List<Combination> {
        val changed = fields.filter { it.key in selected && it.key != "name" }
        val ids = buildSet {
            for (field in changed) {
                fun idsOf(values: Set<String>): Set<String> {
                    if (field.key != PickerAxis.GROUP.id) return values
                    if (values.isEmpty()) return setOf(UNGROUPED)
                    val labels = values.mapNotNull(menu::presetCategory)
                    return menu.categories.filter { it.name in labels }.mapTo(hashSetOf()) { it.id }
                }
                val before = idsOf(field.current)
                val after = idsOf(field.after)
                addAll(before - after)
                addAll(after - before)
            }
        }
        return menu.presets.filter { plan ->
            plan.counts.keys.any { it !in plan.parts && it in ids } ||
                plan.whole.refs.any { it in ids } || plan.parts.values.any { rule -> rule.refs.any { it in ids } } ||
                changed.any { it.key == plan.sameFacet }
        }
    }
}

/** 类别以建议名比较，其他组以标签 ID 比较。重命名一个标签不等于把菜换到了另一组。 */
private fun MealMenu.fieldValues(dish: MenuDish): Map<String, Set<String>> {
    val tags = tagsOf(dish)
    return buildMap {
        put("name", setOf(dish.name))
        for (facet in tagFacets()) {
            val ids = tags.intersect(facet.tags.keys)
            put(facet.id, if (facet.id == PickerAxis.GROUP.id)
                (ids - UNGROUPED).mapTo(linkedSetOf()) { facet.tags.getValue(it) } else ids)
        }
    }
}

/** 只有生效预设与上次已处理的建议不同才发出提醒。缺包不是一份全空的新预设。 */
internal fun MealMenu.comparePreset(dish: MenuDish, library: PackLibrary): DishUpdate? {
    val adoption = dish.adoption ?: return null
    val values = library.presetValues(adoption.source ?: return null)
    if (values.isEmpty() || values == adoption.baseline) return null
    val actual = fieldValues(dish)
    val fields = (values.keys + adoption.baseline.keys).mapNotNull { key ->
        val before = adoption.baseline[key].orEmpty()
        val after = values[key].orEmpty()
        val current = actual[key].orEmpty()
        if (before == after || current == after) return@mapNotNull null
        val personal = key in adoption.personal || current != before
        val blocked = if (key == "name" && hasDishName(after.single(), dish.id)) "菜单中已有同名菜"
            else presetBlock(key, after, dish)
        DishUpdateField(key, before, current, after, personal, blocked)
    }
    return DishUpdate(this, dish, library, values, fields)
}

private fun FamilyLobby.pendingUpdates(library: PackLibrary) = sequence {
    for (menu in menus) {
        if (menu.id in archive) continue
        for (dish in menu.dishes) {
            val update = menu.comparePreset(dish, library) ?: continue
            if (update.fields.isNotEmpty()) yield(update)
        }
    }
}

internal fun FamilyLobby.dishUpdates(library: PackLibrary) = pendingUpdates(library).toList()
internal fun FamilyLobby.hasDishUpdates(library: PackLibrary) = pendingUpdates(library).any()

private fun MenuDish.recordDecision(next: DishAdoption): MenuDish {
    // 只有残留旧版跟包标记的行需要同步这两个字段。外观换成别的餐品后不能再沿用它们。
    val legacy = packCategories != null && foodId == next.source
    return copy(adoption = next,
        packCategories = next.baseline[PickerAxis.GROUP.id].takeIf { legacy },
        packName = name.takeIf { legacy && "name" !in next.personal && next.baseline["name"] == setOf(name) })
}

private fun DishUpdate.applyTo(target: MealMenu, item: MenuDish, selected: Set<String>): Pair<MealMenu, MenuDish> {
    val (menu, next) = target.applyPresetFields(item, values, selected)
    val adoption = requireNotNull(next.adoption)
    val personal = (adoption.personal + fields.map { it.key }) - selected
    val changed = next.recordDecision(adoption.copy(baseline = values, personal = personal)).rememberSource(library)
    return menu to changed
}

private fun MealMenu.replaceDish(item: MenuDish) = copy(dishes = dishes.map { if (it.id == item.id) item else it })

/** 草稿只接收和保存时仍相同的字段，不恢复已经取消的菜，不触碰改过的值或另一个来源。 */
private fun EditBasket.mergeUpdate(row: DishUpdate, selected: Set<String>, saved: MealMenu): EditBasket {
    val draft = menu.dishes.find { it.id == row.dish.id } ?: return this
    val original = requireNotNull(row.dish.adoption)
    if (draft.adoption?.source != original.source) return this

    var target = menu
    fun merge(item: MenuDish): MenuDish {
        if (item.id != draft.id || item.adoption?.source != original.source) return item
        val current = menu.fieldValues(item)
        val touched = requireNotNull(item.adoption).personal - original.personal
        val accept = row.fields.mapNotNullTo(linkedSetOf()) { field ->
            val key = field.key
            if (key !in selected || key in touched || current[key].orEmpty() != field.current ||
                target.presetBlock(key, field.after, item) != null ||
                key == "name" && menu.hasDishName(field.after.single(), item.id)) null else key
        }
        // 新建的类别必须沿用已保存菜单的 ID，不能在草稿里再分配一次。
        val wanted = row.values[PickerAxis.GROUP.id].orEmpty().mapNotNull(menu::presetCategory)
        val missing = if (PickerAxis.GROUP.id !in accept) emptyList() else saved.categories.filter { added ->
            added.name in wanted && target.categories.none { it.name == added.name || it.id == added.id }
        }
        if (missing.isNotEmpty()) target = target.copy(categories =
            target.categories.filterNot { it.id == UNGROUPED } + missing + MenuCategory(UNGROUPED, UNGROUPED))
        val (next, merged) = row.applyTo(target, item, accept)
        target = next
        return merged
    }

    val updated = merge(draft)
    val editing = if (editingId == draft.id) inputDish() else null
    var title = writing
    val next = mapStoredDishes { item ->
        val merged = merge(item)
        if (item == editing) title = merged.name
        merged
    }
    return next.copy(menu = target.replaceDish(updated), writing = title)
}

/** 未勾选即保留该字段，只消去本次差异；空集就是「保留原样」。不经过菜单保存或定餐流程。 */
internal fun FamilyLobby.resolveDishUpdate(row: DishUpdate, selected: Set<String>): FamilyLobby {
    if (row.menu.id in archive || row.menu !in menus) return this
    if (selected.any { key -> row.fields.none { it.key == key && it.blocked == null } }) return this
    val (menu, next) = row.applyTo(row.menu, row.dish, selected)
    val saved = menu.replaceDish(next)
    val draft = drafts[saved.id]?.mergeUpdate(row, selected, saved)
    return copy(menus = menus.map { if (it.id == saved.id) saved else it },
        drafts = if (draft == null) drafts else drafts + (saved.id to draft))
}
