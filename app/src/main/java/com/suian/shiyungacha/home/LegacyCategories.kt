package com.suian.shiyungacha

import java.util.UUID

/** 旧菜单允许同一分类 ID 代表不同名称。待选餐存于另一份文件，须能按原 ID 和名称找到拆分后的分类。 */
internal fun splitCategoryId(id: String, name: String): String =
    UUID.nameUUIDFromBytes("category:${id.length}:$id$name".toByteArray()).toString()

/** 仅在首建本机库时执行。旧版只按分类计份，原来的单品、菜单及搭配身份都不变。 */
internal fun FamilyLobby.migrateCategories(): FamilyLobby {
    if (seenDefinitions.isNotEmpty() || tagLibrary.isNotEmpty()) return this
    val original = menus + drafts.values.map { it.menu }
    val categories = original.flatMap { it.categories }.distinct().filterNot { it.id == UNGROUPED }
    if (categories.isEmpty()) return this
    val group = defaultGroups.single { it.id == PickerAxis.GROUP.id }
    val tags = group.tags.toMutableMap()
    // 只出现一个名称时沿用旧 ID，包括用户改过名的预设。冲突时原名优先，其余各自独立。
    for ((id, rows) in categories.groupBy { it.id }) {
        tags[id] = rows.firstOrNull { it.name == group.tags[id] }?.name ?: rows.first().name
    }
    val split = mutableMapOf<MenuCategory, String>()
    for (c in categories) {
        if (tags[c.id] == c.name) continue
        val key = splitCategoryId(c.id, c.name)
        split[c] = key
        tags[key] = c.name
    }
    val seeded = copy(tagLibrary = listOf(group.copy(tags = tags)))
    if (split.isEmpty()) return seeded

    val amounts = tuning.toMutableMap()
    fun migrate(menu: MealMenu, draft: EditBasket? = null): EditBasket {
        val basket = draft ?: EditBasket(menu, menu.defaultCombination)
        val changes = menu.categories.mapNotNull { c -> split[c]?.let { c.id to it } }.toMap()
        if (changes.isEmpty()) return basket
        fun id(key: String) = changes[key] ?: key
        fun dish(value: MenuDish) = value.copy(groups = value.groups.mapTo(linkedSetOf(), ::id))
        fun plan(value: Combination) = value.copy(counts = value.counts.mapKeys { id(it.key) })
        val key = if (draft == null) menu.id else FamilyLobby.editorKey(menu.id)
        amounts[key]?.let { amount -> amounts[key] = amount.copy(counts = amount.counts.mapKeys { id(it.key) }) }
        val next = menu.copy(
            categories = menu.categories.map { it.copy(id = id(it.id)) },
            dishes = menu.dishes.map(::dish), presets = menu.presets.map(::plan),
        )
        return basket.mapStoredDishes(::dish).copy(menu = next, plan = plan(basket.plan))
    }
    val saved = menus.map { migrate(it).menu }
    val editing = drafts.mapValues { (_, draft) -> migrate(draft.menu, draft) }
    return seeded.copy(menus = saved, drafts = editing, tuning = amounts)
}
