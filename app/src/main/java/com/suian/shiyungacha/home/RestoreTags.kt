package com.suian.shiyungacha

/** 同名的自建项优先保留原名。预设始终用原 ID 恢复，不接管同名项的菜品和搭配。 */
private fun restoredName(label: String, used: Collection<String>): String {
    if (tagName(label, used) != null) return label
    var candidate = "$label（预设）"
    var suffix = 2
    while (tagName(candidate, used) == null) candidate = "$label（预设${suffix++}）"
    return candidate
}

/** 恢复出厂定义，不回放曾经移除的菜品标注。立即撤销由管理页还原整次删除前的快照。 */
internal fun FamilyLobby.restoreTagDefaults(): FamilyLobby {
    val byId = tagLibrary.associateByTo(linkedMapOf()) { it.id }
    val missingCategories = mutableSetOf<String>()
    for (preset in defaultGroups) {
        val current = byId[preset.id] ?: preset.copy(
            name = restoredName(preset.name, byId.values.map { it.name }), tags = emptyMap())
        val tags = current.tags.toMutableMap()
        for ((id, label) in preset.tags) {
            if (id in tags) continue
            tags[id] = restoredName(label, tags.values)
            if (preset.id == PickerAxis.GROUP.id) missingCategories.add(id)
        }
        byId[preset.id] = current.copy(tags = tags)
    }
    val category = byId.remove(PickerAxis.GROUP.id)!!
    val restored = listOf(category) + byId.values
    if (restored == tagLibrary) return this
    fun project(menu: MealMenu): MealMenu {
        val next = menu.withLibrary(restored)
        val add = categoriesFor(menu.meal).filter { it.id in missingCategories }.map { c ->
            MenuCategory(c.id, category.tags.getValue(c.id))
        }.filter { c -> next.categories.none { it.id == c.id || it.name == c.name } }
        if (add.isEmpty()) return next
        val existing = next.categories.filterNot { it.id == UNGROUPED }
        return next.copy(categories = existing + add + MenuCategory(UNGROUPED, UNGROUPED))
    }
    return copy(tagLibrary = restored,
        menus = menus.map(::project),
        drafts = drafts.mapValues { (_, draft) -> draft.copy(menu = project(draft.menu)) })
}
