package com.suian.shiyungacha

internal val Combination.usesTagRules: Boolean
    get() = whole != TagRule() || parts.isNotEmpty() || sameFacet != null

internal val MealMenu.hasSharedFields: Boolean
    get() = facets.isNotEmpty() || presets.any { it.usesTagRules } ||
        dishes.any { it.adoption != null || it.tagIds.isNotEmpty() }

internal val MealMenu.hasSharedPrices: Boolean
    get() = dishes.any { dish -> dish.priceFen != null || dish.variants.any { it.priceFen != null } }

/** 价格按次授权；预算是常用搭配的条件，不随单价一起移除。 */
internal fun MealMenu.withoutPrices(): MealMenu {
    if (!hasSharedPrices) return this
    return copy(dishes = dishes.map { dish ->
        dish.copy(priceFen = null, variants = dish.variants.map { it.copy(priceFen = null) })
    })
}

/** 同一张签面可由多行或多道菜共用，预览和安装都按附件去重。 */
internal val MealMenu.sharedPhotos: Map<String, String>
    get() = buildMap {
        for (dish in dishes) {
            dish.photo?.let { putIfAbsent(it, dish.name) }
            for (row in dish.variants) row.appearance?.photo?.let { putIfAbsent(it, dish.name) }
        }
    }

internal val MealMenu.sharedPhotoNames get() = sharedPhotos.keys

internal fun MenuDish.mapSharedPhotos(rename: (String) -> String): MenuDish =
    copy(photo = photo?.let(rename), variants = variants.map { row ->
        val face = row.appearance
        if (face?.photo == null) row else row.copy(appearance = face.copy(photo = rename(face.photo)))
    })

/** 文件自带的规则和接收方的规则都要满足。旧中文分栏、类别和额外标签一并按 ID 计数。 */
internal fun MealMenu.singleChoiceConflict(): Pair<MenuDish, DishFacet>? {
    val singles = buildMap {
        for (group in tagFacets()) if (group.single) {
            for (id in group.tags.keys) put(id, group)
        }
    }
    if (singles.isEmpty()) return null
    for (dish in dishes) for (option in optionsFor(dish)) {
        val selected = mutableSetOf<String>()
        for (id in option.tags) {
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
    // 旧菜单可能只有内置分栏而没有快照。规格引用的是 ID，接收方曾删除该组时也要能辨认。
    val implied = if (!explicitFacets && dishes.any { it.variants.isNotEmpty() }) {
        tagFacets().filter { group -> group.id != PickerAxis.GROUP.id && facets.none { it.id == group.id } }
    } else emptyList()
    if (facets.isEmpty() && implied.isEmpty()) return this
    val tags = mutableSetOf<String>()
    val shared = mutableSetOf<String>()
    for (dish in dishes) {
        tags.addAll(tagsOf(dish))
        for (variant in dish.variants) tags.addAll(variant.tagIds)
    }
    for (plan in presets) {
        tags.addAll(plan.whole.refs)
        for (rule in plan.parts.values) tags.addAll(rule.refs)
        plan.sameFacet?.let(shared::add)
    }
    val selected = (facets + implied).mapNotNull { group ->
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
    plan.budgetFen?.let { add("预算 ${formatFen(it)}") }
    plan.sameFacet?.let { id ->
        val group = tagFacets().first { it.id == id }
        add(if (group.name == "店铺") "同一家店" else "同一${group.name}")
    }
    if (plan.whole.refs.isNotEmpty()) add("整餐条件")
    if (plan.parts.values.any { it.refs.isNotEmpty() }) add("每份条件")
}.joinToString(" · ", prefix = "${plan.name}（", postfix = "）")
