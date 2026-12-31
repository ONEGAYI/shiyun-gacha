package com.suian.shiyungacha

internal val Combination.usesTagRules: Boolean
    get() = whole != TagRule() || parts.isNotEmpty() || sameFacet != null

internal val MealMenu.hasSharedFields: Boolean
    get() = facets.isNotEmpty() || presets.any { it.usesTagRules } ||
        dishes.any { it.adoption != null || it.tagIds.isNotEmpty() }

/** 文件自带的规则和接收方的规则都要满足。旧中文分栏、类别和额外标签一并按 ID 计数。 */
internal fun MealMenu.singleChoiceConflict(): Pair<MenuDish, DishFacet>? {
    val singles = buildMap {
        for (group in tagFacets()) if (group.single) {
            for (id in group.tags.keys) put(id, group)
        }
    }
    if (singles.isEmpty()) return null
    for (dish in dishes) {
        val selected = mutableSetOf<String>()
        for (id in tagsOf(dish)) {
            val group = singles[id] ?: continue
            if (!selected.add(group.id)) return dish to group
        }
    }
    return null
}

/**
 * 菜单打开时可见整个标签库，分享时只带本菜单类别、菜品实际标注和常用搭配引用。
 * 预设的历史字段基准随单品保存，不借它把已删除或不再使用的本机标签重新注册到对方手机。
 */
internal fun MealMenu.forSharing(): MealMenu {
    if (facets.isEmpty()) return this
    val tags = mutableSetOf<String>()
    val shared = mutableSetOf<String>()
    for (dish in dishes) tags.addAll(tagsOf(dish))
    for (plan in presets) {
        tags.addAll(plan.whole.refs)
        for (rule in plan.parts.values) tags.addAll(rule.refs)
        plan.sameFacet?.let(shared::add)
    }
    val selected = facets.mapNotNull { group ->
        if (group.id == PickerAxis.GROUP.id) {
            val local = categories.filterNot { it.id == UNGROUPED }.associate { it.id to it.name }
            return@mapNotNull group.copy(tags = local)
        }
        val used = group.tags.filterKeys { it in tags }
        // 即使暂时没有该店的菜，也要保留「同一家」的约束，不能偷偷退回跨店任选。
        if (used.isEmpty() && group.id !in shared) null else group.copy(tags = used)
    }
    return copy(facets = selected)
}

internal fun MealMenu.sharedPlanLabel(plan: Combination): String = buildList {
    add("${plan.portions} 份")
    plan.sameFacet?.let { id ->
        val group = tagFacets().first { it.id == id }
        add(if (group.name == "店铺") "同一家店" else "同一${group.name}")
    }
    if (plan.whole.refs.isNotEmpty()) add("整餐条件")
    if (plan.parts.values.any { it.refs.isNotEmpty() }) add("每份条件")
}.joinToString(" · ", prefix = "${plan.name}（", postfix = "）")
