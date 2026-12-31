package com.suian.shiyungacha

private fun MenuDish.adjustVariant(index: Int, reason: String) =
    "请先调整「${name.ifBlank { "未填菜名" }}」的第 ${index + 1} 行规格：$reason"

/** 只核对这次改动的组。另一行没写完不妨碍编辑；不同规格可各选一个不同的值。 */
internal fun DishFacet.singleVariantProblem(
    dish: MenuDish, common: String?, byName: Boolean = false,
): String? {
    for ((index, row) in dish.variants.withIndex()) {
        var selected = common
        for (id in row.tagIds) {
            val label = tags[id] ?: continue
            // 资源包用名称建议类别，新类别可能还没有本机 ID。
            val value = if (byName) label else id
            if (selected != null && selected != value)
                return dish.adjustVariant(index, "「$name」里，公共标签和这行规格合计只能选一个标签。")
            selected = value
        }
    }
    return null
}

/** 删除、合并、替换只改引用，不能重建行或把规格打到公共标签上。 */
internal fun MenuDish.rewriteVariantTags(removed: Set<String>, target: String?): MenuDish {
    if (variants.none { row -> row.tagIds.any { it in removed } }) return this
    return copy(variants = variants.map { row ->
        if (row.tagIds.none { it in removed }) row
        else row.copy(tagIds = row.tagIds.mapNotNullTo(linkedSetOf()) { if (it in removed) target else it })
    })
}

/** 写入前按新菜单校验；未写完的输入可有空行，不能因此漏掉本次新造成的空行或重合。 */
internal fun MealMenu.rewriteProblem(before: MenuDish, after: MenuDish): String? {
    val error = variantError(after) ?: return null
    val first = mutableMapOf<Set<String>, Int>()
    for ((index, row) in after.variants.withIndex()) {
        val previous = before.variants[index].tagIds
        if (row.tagIds.isEmpty() && previous.isNotEmpty())
            return before.adjustVariant(index, "改动后这行将没有标签。")
        val other = first.putIfAbsent(row.tagIds, index)
        if (other != null && previous != before.variants[other].tagIds)
            return before.adjustVariant(index, "改动后会与第 ${other + 1} 行相同。")
    }
    // 同组改写不会增加单选组的值。只检查改动行是否有悬空引用，保留其他未完成输入。
    val valid = tagFacets().flatMapTo(hashSetOf()) { it.tags.keys } - UNGROUPED
    val broken = after.variants.indices.firstOrNull { i ->
        after.variants[i] != before.variants[i] && !valid.containsAll(after.variants[i].tagIds)
    }
    return broken?.let { before.adjustVariant(it, error) }
}
