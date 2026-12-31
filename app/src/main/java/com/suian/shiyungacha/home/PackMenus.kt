package com.suian.shiyungacha

/** 分类建议按名称集合比较；「未分类」由实际归类为空表达。 */
internal val PackFood.recommended get() = categories.toSet() - UNGROUPED

/** 快速勾选、逐项套用和后续更新共用同一份已解析的建议，包含独立标签包的关联。 */
internal fun PackLibrary.presetValues(foodId: String): Map<String, Set<String>> {
    val food = foods[foodId] ?: return emptyMap()
    val tags = labels.tagsFor(foodId).groupBy({ it.facet }, { it.id })
    return buildMap {
        put("name", setOf(food.name))
        for (axis in PickerAxis.entries) {
            put(axis.id, if (axis == PickerAxis.GROUP) food.recommended else emptySet())
        }
        for ((facet, ids) in tags) put(facet, ids.toSet())
    }
}

/** 仅旧数据需要从原有库名和分类建议建立基准。显式只借外观的菜永远不靠 foodId 推断来源。 */
private fun MenuDish.adoptLegacy(library: PackLibrary): MenuDish {
    if (adoption != null) return this
    val source = foodId ?: return this
    val food = library.foods[source] ?: return this
    val title = when {
        packCategories != null -> packName
        model != null -> LegacyFoods.menuZipV1.find { it.key == model }?.title
        else -> food.name
    }
    val baseline = library.presetValues(source).toMutableMap()
    if (title != null) baseline["name"] = setOf(title)
    val categories = categoryBaseline ?: food.recommended
    baseline[PickerAxis.GROUP.id] = categories
    val personal = if (name == title) emptySet() else setOf("name")
    return copy(packName = title?.takeIf { it == name }, packCategories = categories,
        adoption = DishAdoption(source, baseline, personal))
}

/** 题字和签面按实际菜名、外观刷新；新库名只在确认更新时写入。 */
internal fun MenuDish.followPacks(library: PackLibrary) = adoptLegacy(library).rememberSource(library)

internal fun MealMenu.followPacks(library: PackLibrary) = copy(dishes = dishes.map {
    val dish = it.followPacks(library)
    comparePreset(dish, library)?.rememberMatches() ?: dish
})

/** 只更新目录描述和比较基准，不经过保存菜单的导航、清草稿或定餐逻辑。 */
internal fun FamilyLobby.followPacks(library: PackLibrary) = copy(
    menus = menus.map { it.followPacks(library) },
    drafts = drafts.mapValues { (_, it) -> it.followPacks(library) },
)

/** 外观变动看生效文件；独立标签包可能只改了关联，必须另按采用的预设比较。 */
internal fun PackComparison.affectedMenus(base: PackLibrary, book: FamilyLobby): List<MealMenu> {
    val artwork = effective.filterNot { it.endsWith("/food.json") }.mapNotNullTo(hashSetOf(), ::foodIdAt)
    fun changed(id: String?) = id != null && (id in artwork || base.defines(id) != next.defines(id))
    val presets = mutableMapOf<String, Boolean>()
    return book.menus.filter { menu ->
        menu.id !in book.archive && menu.dishes.any { dish ->
            val source = dish.adoption?.source
            changed(dish.foodId) || dish.variants.any { changed(it.appearance?.foodId) } ||
                source != null && presets.getOrPut(source) { base.presetValues(source) != next.presetValues(source) }
        }
    }
}

/** 个人名和待选餐以开出时的菜名为准。纯题字包沿用当前库名，不借用下层旧定义的题字。 */
internal fun PackLibrary.matchesLettering(id: String, title: String, from: ResourcePack): Boolean =
    foods[id]?.name == title && (from.foods[id]?.name ?: title) == title
