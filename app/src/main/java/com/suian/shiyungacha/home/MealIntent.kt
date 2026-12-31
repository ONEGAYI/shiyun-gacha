package com.suian.shiyungacha

import java.text.Normalizer
import java.util.Locale

/** 只引用曾采用的预设，换照片或模型不改变这份来源。 */
internal data class DishAdoption(
    val source: String? = null,
    val baseline: Map<String, Set<String>> = emptyMap(),
    val personal: Set<String> = emptySet(),
)

/** id、名称、标签顺序及单选方式全局复用；启用和参与搭配由各菜单决定。 */
internal data class DishFacet(
    val id: String,
    val name: String,
    val tags: Map<String, String> = emptyMap(),
    val single: Boolean = false,
    val enabled: Boolean = true,
    val draw: Boolean = false,
) {
    // Map.equals 会忽略拖动后的顺序；Compose 和存档均须能观察到它。
    override fun equals(other: Any?) = this === other || (other is DishFacet &&
        id == other.id && name == other.name && single == other.single &&
        enabled == other.enabled && draw == other.draw &&
        tags == other.tags && tags.keys.toList() == other.tags.keys.toList())

    override fun hashCode() = listOf(id, name, tags.entries.toList(), single, enabled, draw).hashCode()
}

/** 各子句同时成立。同一个条件由手动搭配、恢复和换菜共同使用。 */
internal data class TagRule(
    val all: Set<String> = emptySet(),
    val any: Set<String> = emptySet(),
    val none: Set<String> = emptySet(),
) {
    val refs get() = all + any + none
    fun matches(ids: Set<String>) = ids.containsAll(all) &&
        (any.isEmpty() || any.any { it in ids }) && none.none { it in ids }
}

private val fixedTags = PickerAxis.entries.filter { it != PickerAxis.GROUP }
private val legacyIds = fixedTags.associateWith { axis -> axis.legacy.entries.associate { (k, v) -> v to k } }
private val fixedIds = fixedTags.flatMapTo(hashSetOf()) { it.legacy.keys }

internal fun MealMenu.tagFacets(): List<DishFacet> {
    val group = PickerAxis.GROUP
    val result = facets.associateByTo(linkedMapOf()) { it.id }
    if (!explicitFacets) {
        result.putIfAbsent(group.id, DishFacet(group.id, group.label, draw = true))
        for (axis in fixedTags) result.putIfAbsent(axis.id, DishFacet(axis.id, axis.label, axis.legacy))
    }
    val category = result.remove(group.id) ?: return result.values.toList()
    val local = category.copy(tags = categories.associate { it.id to it.name } + (UNGROUPED to UNGROUPED))
    return listOf(local) + result.values
}

/** 旧分栏中文值只在存取边界转换。匹配不从外观或显示名猜标签。 */
internal fun MealMenu.tagsOf(dish: MenuDish): Set<String> = buildSet {
    if (dish.groups.isNotEmpty()) addAll(dish.groups)
    else if (!explicitFacets || facets.any { it.id == PickerAxis.GROUP.id }) add(UNGROUPED)
    for (axis in fixedTags) {
        val ids = legacyIds.getValue(axis)
        for (tag in axis.values(dish)) ids[tag]?.let(::add)
    }
    addAll(dish.tagIds)
}

internal fun MealMenu.withTags(dish: MenuDish, ids: Set<String>): MenuDish {
    val categoriesInMenu = categories.mapTo(hashSetOf()) { it.id }
    val groups = ids.filterTo(linkedSetOf()) { it in categoriesInMenu && it != UNGROUPED }
    fun values(axis: PickerAxis): Set<String> {
        val before = when (axis) {
            PickerAxis.FLAVOR -> dish.flavors
            PickerAxis.METHOD -> dish.methods
            PickerAxis.INGREDIENT -> dish.ingredients
            PickerAxis.GROUP -> emptySet()
        }
        val extra = before - axis.legacy.values.toSet()
        return ids.mapNotNullTo(linkedSetOf()) { axis.legacy[it] } + extra
    }
    return dish.copy(groups = groups, flavors = values(PickerAxis.FLAVOR), methods = values(PickerAxis.METHOD),
        ingredients = values(PickerAxis.INGREDIENT),
        tagIds = ids.filterTo(linkedSetOf()) { it != UNGROUPED && it !in categoriesInMenu && it !in fixedIds })
}

internal fun MealMenu.supports(plan: Combination): Boolean {
    if (plan.counts.values.any { it <= 0 } || !plan.counts.keys.containsAll(plan.parts.keys)) return false
    val usable = tagFacets().filter { it.enabled && it.draw }
    val groups = usable.find { it.id == PickerAxis.GROUP.id }?.tags.orEmpty()
    if (plan.counts.keys.any { it !in plan.parts && it !in groups }) return false
    if (plan.sameFacet != null && usable.none { it.id == plan.sameFacet }) return false
    val valid = usable.flatMapTo(hashSetOf()) { it.tags.keys }
    return valid.containsAll(plan.whole.refs) && plan.parts.values.all { valid.containsAll(it.refs) }
}

internal fun MealMenu.partLabel(plan: Combination, key: String?): String {
    if (key == null) return "任选"
    val rule = plan.parts[key] ?: return categories.find { it.id == key }?.name ?: "已删除分类"
    val names = tagFacets().flatMap { it.tags.entries }.associate { it.key to it.value }
    fun words(tags: Set<String>, sep: String) = tags.joinToString(sep) { names[it] ?: "已删除标签" }
    return buildList {
        if (rule.all.isNotEmpty()) add(words(rule.all, "、"))
        if (rule.any.isNotEmpty()) add(words(rule.any, "或"))
        if (rule.none.isNotEmpty()) add("不含" + words(rule.none, "、"))
    }.joinToString(" · ").ifEmpty { "任选" }
}

private fun dishKey(value: String) =
    Normalizer.normalize(value.singleLineName().trim(), Normalizer.Form.NFKC).lowercase(Locale.ROOT)

internal fun MealMenu.hasDishName(name: String, exceptId: String? = null): Boolean {
    val key = dishKey(name)
    return dishes.any { it.id != exceptId && dishKey(it.name) == key }
}

/** 只处理旧档和导入的重名。优先保留本来就带编号的菜名。 */
internal fun MealMenu.uniqueDishNames(): MealMenu {
    val reserved = dishes.mapTo(hashSetOf()) { dishKey(it.name) }
    if (reserved.size == dishes.size) return this
    val counts = mutableMapOf<String, Int>()
    return copy(dishes = dishes.map { dish ->
        val key = dishKey(dish.name)
        val previous = counts.putIfAbsent(key, 1) ?: return@map dish
        var n = previous
        var next: String
        do {
            val suffix = "（${++n}）"
            val base = dish.name.take(1024 - suffix.length).dropLastWhile { it.isHighSurrogate() }
            next = base + suffix
        } while (!reserved.add(dishKey(next)))
        counts[key] = n
        dish.copy(name = next, packName = null, adoption = dish.adoption?.let { it.copy(personal = it.personal + "name") })
    })
}
