package com.suian.shiyungacha

import java.util.UUID

/** 预览只列文件带来的内容，校验用绑定本机规则后的菜单。确认时按最新标签库重新计算。 */
internal class MenuImport(lobby: FamilyLobby, file: MealMenu) {
    val preview = lobby.localize(file)
    val book = lobby.includeTags(preview)
    val menu = book.bindLibrary(preview)
}

/** 包的组和标签由路径标识，沿用本机改名；自建定义重号时分开保留。 */
internal fun FamilyLobby.localize(incoming: MealMenu): MealMenu {
    val source = incoming.uniqueDishNames()
    if (tagLibrary.isEmpty()) return source
    val existing = tagLibrary.associateBy { it.id }
    val usedGroups = tagLibrary.mapTo(hashSetOf()) { it.name }
    val owner = tagLibrary.flatMap { f -> f.tags.keys.map { it to f.id } }.toMap()
    val groups = mutableMapOf<String, String>()
    val tags = mutableMapOf<String, String>()
    fun distinct(name: String, used: MutableSet<String>): String {
        if (used.add(name)) return name
        var n = 1
        while (!used.add("$name（${++n}）")) Unit
        return "$name（$n）"
    }

    // ZIP 里的 categories 才是分享者实际使用的类别范围，v1/v2 没有 facets。
    val category = source.facets.find { it.id == PickerAxis.GROUP.id }
        ?: DishFacet(PickerAxis.GROUP.id, PickerAxis.GROUP.label, draw = true)
    val definitions = listOfNotNull(category.takeIf { source.categories.any { c -> c.id != UNGROUPED } }
        ?.copy(tags = source.categories.associate { it.id to it.name })) +
        source.facets.filterNot { it.id == category.id }
    val imported = definitions.map { group ->
        val local = existing[group.id]
        val pack = PackSchema.facet.matches(group.id)
        val conflict = local != null && !pack && group.id != category.id && local.name != group.name
        val facetId = if (conflict) UUID.randomUUID().toString() else group.id
        groups[group.id] = facetId
        val target = existing[facetId]
        val names = target?.tags?.values.orEmpty().toMutableSet()
        val remapped = buildMap {
            for ((id, name) in group.tags) {
                if (id == UNGROUPED) continue
                val known = target?.tags?.get(id)
                val stable = pack && PackSchema.tag.matches(id)
                val key = if (owner[id] != null && (owner[id] != facetId || (!stable && known != name)))
                    UUID.randomUUID().toString() else id
                tags[id] = key
                put(key, if (key == id && known != null) known else distinct(name, names))
            }
        }
        group.copy(id = facetId, name = target?.name ?: distinct(group.name, usedGroups),
            tags = remapped, single = target?.single ?: group.single)
    }
    fun tag(id: String) = tags[id] ?: id
    fun group(id: String) = groups[id] ?: id
    fun values(ids: Set<String>) = ids.mapTo(linkedSetOf(), ::tag)
    fun rule(r: TagRule) = TagRule(values(r.all), values(r.any), values(r.none))
    val labels = imported.find { it.id == PickerAxis.GROUP.id }?.tags.orEmpty()
    return source.copy(facets = imported, categories = source.categories.map { category ->
        val id = tag(category.id)
        MenuCategory(id, labels[id] ?: category.name)
    }, presets = source.presets.map { plan ->
        plan.copy(counts = plan.counts.mapKeys { (id, _) -> if (id in plan.parts) id else tag(id) },
            parts = plan.parts.mapValues { rule(it.value) }, whole = rule(plan.whole),
            sameFacet = plan.sameFacet?.let(::group))
    }, dishes = source.dishes.map { dish ->
        // 只有实际标注和搭配使用本机 ID。预设采纳记录要和原包比较，不能跟着重编号。
        dish.copy(groups = values(dish.groups), tagIds = values(dish.tagIds),
            variants = dish.variants.map { it.copy(tagIds = values(it.tagIds)) })
    })
}
