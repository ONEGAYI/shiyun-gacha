package com.suian.shiyungacha

import java.util.UUID

internal val PortionEdit.hasWholeConditions get() = whole.refs.isNotEmpty() || sameFacet != null
internal val PortionEdit.hasMealLimits get() = hasWholeConditions || budgetFen != null
internal val PortionEdit.canNamePreset get() = !single || hasMealLimits || name.isNotEmpty()

/** 空框表示不限；金额尚未填对时不生成搭配，不能把解析失败当成取消预算。 */
internal fun PortionEdit.withBudget(text: String): PortionEdit? {
    val limit = if (text.isEmpty()) null else parseYuan(text) ?: return null
    if (limit == budgetFen) return this
    return copy(budgetFen = limit, allowRepeat = false, preset = null)
}

internal fun PortionEdit.withWhole(rule: TagRule, shared: String?): PortionEdit {
    if (whole == rule && sameFacet == shared) return this
    return copy(whole = rule, sameFacet = shared, single = counts.isEmpty(),
        allowRepeat = false, preset = null)
}

internal data class ConditionRow(val id: String?, val rule: TagRule, val count: Int)

/** 整餐条件下直接给「任选」加份，点加号前仍是默认的一份，不占用分类行。 */
internal fun PortionEdit.conditionRows(): List<ConditionRow> {
    if (single) return if (hasMealLimits) listOf(ConditionRow(null, TagRule(), 1)) else emptyList()
    return counts.mapNotNull { (id, count) -> parts[id]?.let { ConditionRow(id, it, count) } }
}

private fun newConditionId() = UUID.randomUUID().toString()
private fun <T> Map<String, T>.renameRow(old: String, id: String) = mapKeys { if (it.key == old) id else it.key }

internal fun PortionEdit.categoryCount(id: String) = if (single || id in parts) 0 else counts[id] ?: 0

internal fun PortionEdit.withCategoryCount(
    id: String, count: Int, newId: () -> String = ::newConditionId,
): PortionEdit {
    if (id !in parts) return adjust(id, count)
    if (count <= 0) return this
    // 导入或恢复的条件行恰好占用分类 ID 时，先为原行换一个独立 ID。
    val key = newId()
    return copy(counts = counts.renameRow(id, key), parts = parts.renameRow(id, key)).adjust(id, count)
}

/** 分类行从原类别开始选；新行不预选类别。 */
internal fun PortionEdit.partRule(row: String?): TagRule = when (row) {
    null -> TagRule()
    else -> parts[row] ?: TagRule(all = setOf(row))
}

internal fun PortionEdit.withPart(
    row: String?, rule: TagRule, count: Int, newId: () -> String = ::newConditionId,
): PortionEdit {
    if (count <= 0) return if (row == null) this else adjust(row, 0)
    if (row != null && partRule(row) == rule)
        return if (count == counts[row]) this else adjust(row, count)

    // 分类行改成条件行时原位换 ID，保留原有出菜顺序，分类加号仍能另加一份。
    val id = row?.takeIf { it in parts } ?: newId()
    val next = adjust(row ?: id, count)
    return next.copy(
        counts = if (row == null || id == row) next.counts else next.counts.renameRow(row, id),
        parts = parts + (id to rule),
    )
}

internal fun PortionEdit.reduceTo(remaining: Map<String, Int>) = copy(
    single = false, counts = remaining, parts = parts.filterKeys { it in remaining },
    allowRepeat = false, preset = null,
)

internal enum class ConditionMode(val label: String) {
    ALL("全部满足"), ANY("满足任一"), NONE("排除");

    fun tags(rule: TagRule) = when (this) {
        ALL -> rule.all
        ANY -> rule.any
        NONE -> rule.none
    }
}

/** 同一标签改选另一种条件时直接移动；只有「全部满足」受单选组限制。 */
internal fun TagRule.toggleCondition(facet: DishFacet, id: String, mode: ConditionMode): TagRule {
    val without = copy(all = all - id, any = any - id, none = none - id)
    if (id in mode.tags(this)) return without
    return when (mode) {
        ConditionMode.ALL -> without.copy(all = (if (facet.single) all - facet.tags.keys else all) + id)
        ConditionMode.ANY -> without.copy(any = any + id)
        ConditionMode.NONE -> without.copy(none = none + id)
    }
}

internal class ConditionChoices(private val menu: MealMenu) {
    val facets = menu.tagFacets().filter { it.enabled && it.draw && it.tags.isNotEmpty() }
    private val groups = facets.associateBy { it.id }
    private val labels = buildMap {
        val occurrences = facets.flatMap { it.tags.values }.groupingBy { it }.eachCount()
        facets.forEach { facet ->
            facet.tags.forEach { (id, label) ->
                put(id, if (occurrences[label] == 1) label else facet.name + "·" + label)
            }
        }
    }

    fun canUse(rule: TagRule, shared: String?) =
        labels.keys.containsAll(rule.refs) && (shared == null || shared in groups)

    /** 每道菜只计一个满足全部单份条件的规格。整桌总价、共用同一标签和重复策略交给开席检查。 */
    fun eligible(
        rule: TagRule, shared: String?, part: TagRule = TagRule(), budgetFen: Long? = null,
    ): List<Set<String>> {
        if (!canUse(rule, shared) || !canUse(part, null)) return emptyList()
        // 「未分类」可以单独抽，但不能当成各份实际拥有的共同类别。
        val common = shared?.let { groups.getValue(it).tags.keys - UNGROUPED }
        return menu.dishes.mapNotNull { dish ->
            menu.drawingOptions(dish, rule, part).firstOrNull { option ->
                val price = option.priceFen
                (common == null || option.tags.any { it in common }) &&
                    (budgetFen == null || price != null && price <= budgetFen)
            }?.tags
        }
    }

    fun summary(rule: TagRule, shared: String? = null) = buildList {
        if (shared != null) add(groups[shared]?.let { "同一" + it.name } ?: "共同标签组已失效")
        ConditionMode.entries.forEach { mode ->
            val tags = mode.tags(rule)
            if (tags.isNotEmpty()) add(mode.label + "：" + tags.joinToString("、") { labels[it] ?: "已失效标签" })
        }
    }.joinToString("\n").ifEmpty { "任选" }
}
