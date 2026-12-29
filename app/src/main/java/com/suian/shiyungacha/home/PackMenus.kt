package com.suian.shiyungacha

/** 分类建议按名称集合比较；「未分类」由实际归类为空表达。 */
internal val PackFood.recommended get() = categories.toSet() - UNGROUPED

internal fun MenuDish.followPacks(library: PackLibrary): MenuDish {
    val food = library.foods[foodId] ?: return this
    // 有旧模型键时按当年的名字认原名，不能让恰好同名的新包接管已有的个人名。
    val follow = when {
        packCategories != null -> packName == name
        model != null -> LegacyFoods.menuZipV1.any { it.key == model && it.title == name }
        else -> name == food.name
    }
    return copy(name = if (follow) food.name else name, packName = food.name.takeIf { follow },
        packCategories = categoryBaseline ?: food.recommended).rememberSource(library)
}

internal fun MealMenu.followPacks(library: PackLibrary): MealMenu {
    val names = categories.associate { it.id to it.name }
    return copy(dishes = dishes.map { dish ->
        val next = dish.followPacks(library)
        val after = library.foods[dish.foodId]?.recommended
        // 已经按新建议归好类时，记下这次基准；日后手动改类不应唤醒过时的提醒。
        if (after != null && next.packCategories != after && change(next, after, names) == null)
            next.copy(packCategories = after)
        else next
    })
}

/** 只更新目录描述和比较基准，不经过保存菜单的导航、清草稿或定餐逻辑。 */
internal fun FamilyLobby.followPacks(library: PackLibrary) = copy(
    menus = menus.map { it.followPacks(library) },
    drafts = drafts.mapValues { (_, it) -> it.followPacks(library) },
)

internal data class CategoryChange(
    val menu: MealMenu, val dish: MenuDish,
    val before: Set<String>, val after: Set<String>,
    val current: Set<String>, val proposed: Set<String>,
    val plans: List<Combination>,
)

private fun MealMenu.change(dish: MenuDish, after: Set<String>, names: Map<String, String>): CategoryChange? {
    val before = dish.categoryBaseline ?: return null
    if (before == after) return null
    // 只增减建议发生变化的成员关系，保留自行加入的类别和改过名的类别。
    val current = dish.groups.mapNotNullTo(linkedSetOf()) { names[it] }.ifEmpty { setOf(UNGROUPED) }
    val proposed = (current - UNGROUPED - (before - after) + (after - before)).ifEmpty { setOf(UNGROUPED) }
    if (proposed == current) return null
    val changed = (current - proposed) + (proposed - current)
    val plans = presets.filter { plan -> plan.counts.keys.any { names[it] in changed } }
    return CategoryChange(this, dish, before, after, current, proposed, plans)
}

/** 直接对照当前赢家和菜单中上次处理过的建议。冷启动、回退和调序无需重放历史事件。 */
internal fun FamilyLobby.categoryChanges(library: PackLibrary): List<CategoryChange> = buildList {
    for (menu in menus) {
        if (menu.id in archive) continue
        val names = menu.categories.associate { it.id to it.name }
        for (dish in menu.dishes) {
            val after = library.foods[dish.foodId]?.recommended ?: continue
            menu.change(dish, after, names)?.let { add(it) }
        }
    }
}

/** 每次只确认一项；不删分类、不改搭配，也不把编辑中的草稿覆盖到菜单上。 */
internal fun FamilyLobby.resolveCategory(change: CategoryChange, sync: Boolean): FamilyLobby {
    val original = menus.find { it == change.menu } ?: return this
    var menu = original
    val dish = change.dish.copy(packCategories = change.after)
    val updated = if (!sync) dish else {
        val wanted = change.proposed - UNGROUPED
        for (name in wanted) {
            if (menu.categories.none { it.name == name }) menu = menu.category(null, name) ?: return this
        }
        dish.copy(groups = menu.categories.filter { it.name in wanted }.mapTo(linkedSetOf()) { it.id })
    }
    val saved = menu.copy(dishes = menu.dishes.map { if (it.id == dish.id) updated else it })
    return copy(menus = menus.map { if (it.id == saved.id) saved else it })
}

/** 个人名和待选餐以开出时的菜名为准。纯题字包沿用当前库名，不借用下层旧定义的题字。 */
internal fun PackLibrary.matchesLettering(id: String, title: String, from: ResourcePack): Boolean =
    foods[id]?.name == title && (from.foods[id]?.name ?: title) == title
