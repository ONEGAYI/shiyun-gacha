package com.suian.shiyungacha

import java.util.UUID

/** 菜单文件里的 ID 只描述发送端。复用相同定义，不让重号或同名接管本机标签。 */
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
        val fixed = PickerAxis.entries.any { it.id == group.id }
        val conflict = local != null && !fixed && (local.name != group.name || local.single != group.single)
        val facetId = if (conflict) UUID.randomUUID().toString() else group.id
        groups[group.id] = facetId
        val target = existing[facetId]
        val names = target?.tags?.values.orEmpty().toMutableSet()
        val remapped = buildMap {
            for ((id, name) in group.tags) {
                if (id == UNGROUPED) continue
                val known = target?.tags?.get(id)
                val builtIn = PickerAxis.entries.any { id in it.legacy }
                val key = if (owner[id] != null && (owner[id] != facetId || (!builtIn && known != name)))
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
        dish.copy(groups = values(dish.groups), tagIds = values(dish.tagIds), adoption = dish.adoption?.let { a ->
            a.copy(personal = a.personal.mapTo(linkedSetOf(), ::group),
                baseline = a.baseline.mapKeys { group(it.key) }.mapValues { (k, vs) ->
                    if (k == "name" || k == PickerAxis.GROUP.id) vs else values(vs)
                })
        })
    })
}
