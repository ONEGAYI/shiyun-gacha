package com.suian.shiyungacha

private val categoryId = PickerAxis.GROUP.id
internal val defaultGroups = PickerAxis.entries.map { axis ->
    val category = axis == PickerAxis.GROUP
    val tags = if (category) Meal.entries.flatMap(::categoriesFor)
        .filterNot { it.id == UNGROUPED }.associate { it.id to it.name } else axis.legacy
    DishFacet(axis.id, axis.label, tags, draw = category)
}

private val standard = defaultGroups.mapTo(hashSetOf()) { it.id }

/** 菜单只决定组开关、能否参与搭配和实际类别，显示名与选项来自本机库。 */
internal fun MealMenu.withLibrary(library: List<DishFacet>, explicit: Boolean = true): MealMenu {
    if (!explicit && library.isEmpty()) return this
    val flags = facets.associateBy { it.id }
    val available = library.map { group ->
        val local = flags[group.id]
        group.copy(enabled = local?.enabled ?: (group.id in standard || PackSchema.facet.matches(group.id)),
            draw = local?.draw ?: (group.id == categoryId))
    }
    val names = library.find { it.id == categoryId }?.tags
    val local = if (explicit && names == null) emptyList()
        else categories.map { c -> names?.get(c.id)?.let { c.copy(name = it) } ?: c }
    return copy(categories = local, facets = available, explicitFacets = explicit)
}

internal fun FamilyLobby.bindLibrary(menu: MealMenu): MealMenu =
    menu.withLibrary(tagLibrary, explicit = categoryId in seenDefinitions || menu.explicitFacets)

private fun FamilyLobby.distribute(library: List<DishFacet>): FamilyLobby {
    val book = copy(tagLibrary = library)
    return book.copy(
        menus = menus.map(book::bindLibrary),
        drafts = drafts.mapValues { (_, draft) -> draft.copy(menu = book.bindLibrary(draft.menu)) }
    )
}

/** 新增定义可跨菜单复用；修改、合并和删除必须由标签管理页显式执行。 */
internal fun FamilyLobby.includeTags(menu: MealMenu): FamilyLobby {
    if (menu.facets.isEmpty() && tagLibrary.isEmpty() && seenDefinitions.isEmpty()) return this
    val byId = tagLibrary.associateByTo(linkedMapOf()) { it.id }
    val supplied = menu.facets.mapTo(hashSetOf()) { it.id }
    val seen = seenDefinitions.toMutableSet()
    for (group in menu.tagFacets()) {
        val current = byId[group.id]
        // 分享文件会省略未使用的组，不能因此把本机已删除的预设补回来。
        if (group.id !in supplied) {
            if (group.id == categoryId && menu.categories.none { it.id != UNGROUPED }) continue
            if (group.id != categoryId && (current != null || group.id in seenDefinitions)) continue
        }
        // 先收到菜单、后来才装包，也要记住已见过的定义，避免复活其间删掉的组或标签。
        if (PackSchema.facet.matches(group.id)) seen.add(group.id)
        group.tags.keys.filterTo(seen, PackSchema.tag::matches)
        val additions = group.tags.filterKeys { it != UNGROUPED && it !in current?.tags.orEmpty() }
        if (current == null) byId[group.id] = group.copy(tags = additions, enabled = true, draw = group.id == categoryId)
        else if (additions.isNotEmpty()) byId[group.id] = current.copy(tags = current.tags + additions)
    }
    val next = byId.values.toList()
    if (next == tagLibrary && seen == seenDefinitions) return this
    return copy(seenDefinitions = seen).distribute(next)
}

/** 首次发现的资源包标签作为本机初值。停包不移除；重开、切包不复活用户删除的标签。 */
internal fun FamilyLobby.registerDefinitions(library: PackLibrary): FamilyLobby =
    migrateCategories().registerPackLabels(library)

private fun FamilyLobby.registerPackLabels(library: PackLibrary): FamilyLobby {
    val seen = seenDefinitions.toMutableSet()
    val byId = tagLibrary.associateByTo(linkedMapOf()) { it.id }
    val provided = library.labels.facets.map { group ->
        DishFacet(group.id, group.name, library.labels.options[group.id].orEmpty().associate { it.id to it.name })
    }
    for (definition in defaultGroups + provided) {
        val fresh = seen.add(definition.id)
        val current = byId[definition.id]
        val newTags = definition.tags.filterKeys { seen.add(it) && it !in current?.tags.orEmpty() }
        if (current == null && fresh) byId[definition.id] = definition.copy(tags = newTags)
        if (current != null && newTags.isNotEmpty()) byId[definition.id] = current.copy(tags = current.tags + newTags)
    }
    if (seen == seenDefinitions) return this
    return copy(seenDefinitions = seen).distribute(byId.values.toList())
}
