package com.suian.shiyungacha

/** null 外观沿用单品；显式的空外观是菜名签。 */
internal data class VariantAppearance(
    val foodId: String? = null,
    val photo: String? = null,
    val reference: MenuReference? = null,
)

internal data class DishVariant(
    val id: String,
    val tagIds: Set<String>,
    val priceFen: Long? = null,
    val appearance: VariantAppearance? = null,
)

/** 一份真实可选的菜。只作投影，不把标签组合或借用的外观写回公共字段。 */
internal data class DishOption(
    val dish: MenuDish,
    val variant: DishVariant?,
    val tags: Set<String>,
    val label: String?,
) {
    val priceFen get() = variant?.priceFen ?: dish.priceFen
    val foodId get() = if (variant?.appearance == null) dish.foodId else variant.appearance.foodId
    val photo get() = if (variant?.appearance == null) dish.photo else variant.appearance.photo
    val model get() = if (variant?.appearance == null) dish.model else null
}

internal fun MealMenu.optionsFor(dish: MenuDish): List<DishOption> {
    val common = tagsOf(dish)
    if (dish.variants.isEmpty()) return listOf(DishOption(dish, null, common, null))
    val groups = tagFacets()
    val categories = groups.find { it.id == PickerAxis.GROUP.id }?.tags.orEmpty()
    return dish.variants.map { row ->
        val tags = if (row.tagIds.any { it in categories && it != UNGROUPED }) common - UNGROUPED else common
        val names = groups.flatMap { group -> group.tags.filterKeys { it in row.tagIds }.values }
        DishOption(dish, row, tags + row.tagIds, names.joinToString(" · "))
    }
}

/** 仅用户指定了这一行才会用到的条件，才解除默认限制。预算和共同标签约束都不是改规格请求。 */
internal fun MealMenu.drawingOptions(
    dish: MenuDish, whole: TagRule, part: TagRule, changeVariant: Boolean = false,
): List<DishOption> {
    val options = optionsFor(dish)
    val default = dish.defaultVariantId
    val explicit = if (default == null || changeVariant) true else {
        val common = tagsOf(dish)
        val refs = (whole.refs + part.refs) - common
        dish.variants.any { v -> v.tagIds.any { it in refs } }
    }
    return options.filter { choice ->
        (explicit || choice.variant?.id == default) && whole.matches(choice.tags) && part.matches(choice.tags)
    }
}

internal fun MealMenu.variantError(dish: MenuDish): String? {
    if (dish.defaultVariantId != null && dish.variants.none { it.id == dish.defaultVariantId })
        return "请重新选择默认规格"
    if (dish.variants.isEmpty()) return null
    val groups = tagFacets()
    val valid = groups.flatMapTo(hashSetOf()) { it.tags.keys } - UNGROUPED
    val identities = hashSetOf<String>()
    val rows = hashSetOf<Set<String>>()
    for (option in optionsFor(dish)) {
        val variant = requireNotNull(option.variant)
        if (variant.id.isBlank() || !identities.add(variant.id)) return "规格编号为空或重复"
        if (variant.tagIds.isEmpty()) return "请给每个规格至少选一个标签"
        if (!valid.containsAll(variant.tagIds)) return "规格使用了不存在的标签"
        if (!rows.add(variant.tagIds)) return "这组标签已有规格"
        val face = variant.appearance
        if (face?.foodId != null && face.photo != null) return "一个规格只能选一种外观"
        for (group in groups) if (group.single && option.tags.count { it in group.tags } > 1)
            return "「${group.name}」是单选组，公共标签和每个规格合计只能选一个"
    }
    return null
}
