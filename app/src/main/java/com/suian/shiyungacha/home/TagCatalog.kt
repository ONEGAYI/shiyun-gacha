package com.suian.shiyungacha

/** 同一道菜可能在保存版、草稿、编辑框中分别带着不同的标签。 */
internal class TagDish(private val menu: MealMenu, val dish: MenuDish, val source: String) {
    val key = menu.id to dish.id
    val name = dish.name.ifBlank { "未填菜名" }
    val common = menu.tagsOf(dish)
    // 合集只用于查找引用，不能据此批量标注或判断单选。
    val ids: Set<String> = if (dish.variants.isEmpty()) common else dish.variants.flatMapTo(common.toMutableSet()) { it.tagIds }
    private val options by lazy { menu.optionsFor(dish) }

    fun locate(problem: String) = "${menu.meal.title} · ${menu.name} · $source\n$problem"

    fun variantLabels(group: DishFacet, tag: String?): List<String> =
        if (dish.variants.isEmpty()) emptyList() else options.mapIndexedNotNull { index, option ->
            val row = option.variant ?: return@mapIndexedNotNull null
            val matches = if (tag == null) row.tagIds.any { it in group.tags } else tag in row.tagIds
            if (matches) "规格 ${index + 1} · ${option.label}" else null
        }

    fun singleProblem(group: DishFacet, kept: String? = null): String? {
        if (dish.variants.isEmpty()) return null
        val selected = kept ?: group.tags.keys.firstOrNull { it != UNGROUPED && it in common }
        return group.singleVariantProblem(dish, selected)?.let(::locate)
    }

    // 整组删除也会清空旧菜单中尚未匹配到新标签 ID 的原始值，确认页须一并列出。
    fun commonLabels(group: DishFacet): Set<String> {
        val old = when (group.id) {
            PickerAxis.GROUP.id -> dish.groups - group.tags.keys - UNGROUPED
            PickerAxis.FLAVOR.id -> dish.flavors - PickerAxis.FLAVOR.legacy.values.toSet()
            PickerAxis.METHOD.id -> dish.methods - PickerAxis.METHOD.legacy.values.toSet()
            PickerAxis.INGREDIENT.id -> dish.ingredients - PickerAxis.INGREDIENT.legacy.values.toSet()
            else -> emptySet()
        }
        return common.mapNotNullTo(linkedSetOf(), group.tags::get) + old
    }

    fun labels(group: DishFacet) = commonLabels(group) + ids.mapNotNull(group.tags::get)
}

internal data class TagRemoval(val book: FamilyLobby?, val problem: String?)

/** 只认上次删除成功后实际写入的那份快照。写盘失败可重试，后续变更不能被旧操作覆盖。 */
internal class TagUndo(val label: String, private val before: FamilyLobby, private val after: FamilyLobby) {
    private var used = false

    fun available(current: FamilyLobby) = !used && current === after

    fun restore(current: FamilyLobby, save: (FamilyLobby) -> Boolean): Boolean {
        if (!available(current) || !save(before)) return false
        used = true
        return true
    }
}

/** 一次操作产生一份可整体写入的快照。已上桌和食记是独立的历史快照，不参与改写。 */
internal class TagCatalog(val book: FamilyLobby, private val panel: Measure? = null) {
    val groups = book.tagLibrary
    private val copies = book.menus + book.drafts.values.map { it.menu }
    val menus = copies.distinctBy { it.id }
    val dishes: List<TagDish> by lazy {
        buildList {
            fun row(menu: MealMenu, dish: MenuDish, source: String) {
                add(TagDish(menu, dish, source))
            }
            book.menus.forEach { menu -> menu.dishes.forEach { row(menu, it, "已保存") } }
            for (draft in book.drafts.values) {
                val menu = draft.menu
                menu.dishes.forEach { row(menu, it, "草稿") }
                // 复制和连续编辑可以积累多份未提交输入。预览和提交遍历同一批字段。
                val editing = draft.inputDish()
                val selected = menu.dishes.mapTo(hashSetOf()) { it.id }
                draft.mapStoredDishes { dish ->
                    val source = when {
                        dish == editing -> "编辑中"
                        dish.id.isNotEmpty() && dish.id !in selected -> "已取消勾选"
                        else -> "未写完"
                    }
                    row(menu, dish, source)
                    dish
                }
            }
        }
    }

    private fun categoryTaken(name: String, except: String? = null) = copies.any { menu ->
        menu.categories.any { it.id != except && it.name == name }
    }

    fun createGroup(value: String, menuId: String? = book.active?.id): FamilyLobby? {
        val group = groups.newTagGroup(value) ?: return null
        return apply(groups + group) { menu ->
            if (menu.id == menuId) menu.withOptions(group.id, true, false) else menu
        }
    }

    fun createTag(groupId: String, value: String, menuId: String? = book.active?.id): FamilyLobby? {
        val tag = groups.find { it.id == groupId }?.newTag(value) ?: return null
        if (groupId == PickerAxis.GROUP.id && categoryTaken(tag.second)) return null
        val added = groups.map { if (it.id == groupId) it.copy(tags = it.tags + tag) else it }
        return apply(added) { menu ->
            if (groupId == PickerAxis.GROUP.id && menu.id == menuId)
                menu.includingCategory(tag.first, tag.second) else menu
        }
    }

    fun includeCategory(tag: String, menuId: String): FamilyLobby? {
        val name = groups.find { it.id == PickerAxis.GROUP.id }?.tags?.get(tag) ?: return null
        if (menus.none { it.id == menuId } || copies.any { menu ->
                menu.id == menuId && menu.categories.any { it.name == name && it.id != tag }
            }) return null
        return apply(groups) { if (it.id == menuId) it.includingCategory(tag, name) else it }
    }

    // 管理页同时编辑保存版与草稿。只改标签，不把未保存的选菜、文字或搭配提交给保存版。
    private fun apply(
        library: List<DishFacet>,
        rewrite: ((MealMenu, MenuDish) -> MenuDish)? = null,
        update: (MealMenu) -> MealMenu = { it },
    ): FamilyLobby {
        val changed = mutableSetOf<String>()
        fun map(menu: MealMenu): MealMenu {
            val next = update(if (library === groups) menu else menu.withLibrary(library))
            if (rewrite == null) return next
            val dishes = menu.dishes.map { rewrite(next, it) }
            if (menu.dishes == dishes) return next
            changed += menu.id
            return next.copy(dishes = dishes)
        }
        val saved = book.menus.map(::map)
        val drafts = book.drafts.mapValues { (_, draft) ->
            val next = map(draft.menu)
            val fields = if (rewrite == null) draft else draft.mapStoredDishes { rewrite(next, it) }
            fields.copy(menu = next, allowRepeat = draft.allowRepeat && draft.menu.dishes == next.dishes)
        }
        val tuning = book.tuning.mapValues { (key, edit) ->
            if (edit.allowRepeat && changed.any { it == key || FamilyLobby.editorKey(it) == key })
                edit.copy(allowRepeat = false) else edit
        }
        return book.copy(tagLibrary = library, menus = saved, drafts = drafts, tuning = tuning)
    }

    fun rename(groupId: String, tag: String?, value: String): FamilyLobby? {
        val group = groups.find { it.id == groupId } ?: return null
        if (tag == null) {
            val name = tagName(value, groups.filterNot { it.id == groupId }.map { it.name }) ?: return null
            return apply(groups.map { if (it.id == groupId) it.copy(name = name) else it })
        }
        if (tag == UNGROUPED || tag !in group.tags) return null
        val name = tagName(value, (group.tags - tag).values) ?: return null
        if (groupId == PickerAxis.GROUP.id && categoryTaken(name, tag)) return null
        return apply(groups.map { if (it.id == groupId) it.copy(tags = it.tags + (tag to name)) else it })
    }

    fun move(groupId: String, tag: String?, step: Int): FamilyLobby? {
        val group = groups.find { it.id == groupId } ?: return null
        val order = if (tag == null) groups.map { it.id } else group.tags.keys.toList()
        val from = order.indexOf(tag ?: groupId)
        val to = from + step
        if (step !in listOf(-1, 1) || from < 0 || to !in order.indices) return null
        if (tag == null && (groupId == PickerAxis.GROUP.id || order[to] == PickerAxis.GROUP.id)) return null
        val moved = order.toMutableList().apply { add(to, removeAt(from)) }
        val ranks = moved.withIndex().associate { it.value to it.index }
        if (tag == null) return apply(groups.sortedBy { ranks.getValue(it.id) })
        val changed = group.copy(tags = moved.associateWith { group.tags.getValue(it) })
        return apply(groups.map { if (it.id == groupId) changed else it }) { menu ->
            if (groupId != PickerAxis.GROUP.id) menu else menu.copy(
                categories = menu.categories.sortedBy { ranks[it.id] ?: Int.MAX_VALUE })
        }
    }

    /** 同一组合可能已存为常用、处于草稿、停在调份面板。含未应用的临时份数也不能悬空。 */
    fun references(groupId: String, tag: String? = null, menuId: String? = null): List<String> {
        val group = groups.find { it.id == groupId } ?: return emptyList()
        val category = groupId == PickerAxis.GROUP.id
        fun uses(menu: MealMenu, plan: Combination): Boolean {
            // 每套菜单只启用一部分类别。「未分类」能单独点份，不能用作共享类别。
            val available = if (category) menu.categories.mapTo(hashSetOf()) { it.id } - UNGROUPED else group.tags.keys
            val keys = when {
                tag != null -> setOf(tag)
                category -> available + UNGROUPED
                else -> available
            }
            return (plan.sameFacet == groupId && (tag == null || available == keys)) ||
                (category && plan.counts.keys.any { it !in plan.parts && it in keys }) ||
                plan.whole.refs.any { it in keys } || plan.parts.values.any { rule -> rule.refs.any { it in keys } }
        }
        val found = linkedSetOf<String>()
        fun check(menu: MealMenu, where: String, plan: Combination) {
            if ((menuId == null || menuId == menu.id) && uses(menu, plan))
                found += "${menu.meal.title} · ${menu.name} · $where"
        }
        book.menus.forEach { menu ->
            menu.presets.forEach { check(menu, "常用「${it.name}」", it) }
        }
        book.drafts.values.forEach { draft ->
            draft.menu.presets.forEach { check(draft.menu, "草稿「${it.name}」", it) }
            check(draft.menu, "本次搭配", draft.plan)
        }
        fun checkPanel(key: String, edit: PortionEdit) {
            val menu = book.drafts.values.find { FamilyLobby.editorKey(it.menu.id) == key }?.menu
                ?: menus.find { it.id == key } ?: return
            val where = if (key == menu.id) "首页调份" else "草稿调份"
            check(menu, where, Combination(counts = edit.counts, whole = edit.whole,
                parts = edit.parts, sameFacet = edit.sameFacet))
        }
        book.tuning.forEach { (key, edit) -> checkPanel(key, edit) }
        panel?.let { checkPanel(it.key, it.amount) }
        return found.toList()
    }

    private fun MealMenu.withOptions(groupId: String, enabled: Boolean, draw: Boolean) =
        copy(facets = editorGroups().map {
            if (it.id == groupId) it.copy(enabled = enabled, draw = draw) else it
        })

    fun configure(groupId: String, menuId: String, enabled: Boolean, draw: Boolean): FamilyLobby? {
        if (groups.none { it.id == groupId } || menus.none { it.id == menuId } || (draw && !enabled)) return null
        if (!draw && references(groupId, menuId = menuId).isNotEmpty()) return null
        return apply(groups) { if (it.id == menuId) it.withOptions(groupId, enabled, draw) else it }
    }

    fun batchProblem(group: DishFacet, tag: String, selected: Set<Pair<String, String>>, add: Boolean): String? {
        if (!add || !group.single || selected.isEmpty()) return null
        return dishes.firstNotNullOfOrNull { row ->
            if (row.key in selected && tag !in row.common) row.singleProblem(group, tag) else null
        }
    }

    fun batch(
        groupId: String, tag: String, selected: Set<Pair<String, String>>, add: Boolean,
    ): FamilyLobby? {
        val group = groups.find { it.id == groupId && tag in it.tags } ?: return null
        if (tag == UNGROUPED || selected.isEmpty() || selected.any { it.second.isEmpty() }) return null
        if (!dishes.mapTo(hashSetOf()) { it.key }.containsAll(selected)) return null
        if (batchProblem(group, tag, selected, add) != null) return null
        val targetMenus = selected.mapTo(hashSetOf()) { it.first }
        val category = groupId == PickerAxis.GROUP.id && add
        val name = group.tags.getValue(tag)
        if (category && copies.any { menu -> menu.id in targetMenus &&
                menu.categories.any { it.name == name && it.id != tag } }) return null
        return apply(groups, rewrite = { menu, dish ->
            if ((menu.id to dish.id) !in selected || (tag in menu.tagsOf(dish)) == add) dish
            else menu.setDishTag(dish, group, tag, add)
        }) { menu ->
            if (category && menu.id in targetMenus) menu.includingCategory(tag, name) else menu
        }
    }

    fun conflicts(group: DishFacet) = dishes.filter { row ->
        row.common.count { it in group.tags } > 1 || row.singleProblem(group) != null
    }

    fun selection(groupId: String, single: Boolean, resolve: Boolean = false): FamilyLobby? {
        val group = groups.find { it.id == groupId }?.copy(single = single) ?: return null
        val next = groups.map { if (it.id == groupId) group else it }
        if (!single) return apply(next)
        val conflicts = conflicts(group)
        if (conflicts.isEmpty()) return apply(next)
        if (!resolve || conflicts.any { it.singleProblem(group) != null }) return null
        return apply(next, rewrite = { menu, dish ->
            val ids = menu.tagsOf(dish)
            if (ids.count { it in group.tags } <= 1) dish
            else menu.setDishTag(dish, group, group.tags.keys.first { it in ids }, true)
        })
    }

    private fun MenuDish.withoutGroup(group: DishFacet): MenuDish {
        val stripped = when (group.id) {
            PickerAxis.GROUP.id -> copy(groups = emptySet())
            PickerAxis.FLAVOR.id -> copy(flavors = emptySet())
            PickerAxis.METHOD.id -> copy(methods = emptySet())
            PickerAxis.INGREDIENT.id -> copy(ingredients = emptySet())
            else -> this
        }.copy(tagIds = tagIds - group.tags.keys)
        return if (this == stripped) this else stripped.personalTag(group.id)
    }

    fun remove(groupId: String, tag: String? = null, target: String? = null, keep: Boolean = false) =
        previewRemoval(groupId, tag, target, keep)?.book

    /** 确认页展示和提交同一份快照。替换保留旧定义；删除和合并不能丢失搭配约束或规格。 */
    fun previewRemoval(groupId: String, tag: String?, target: String?, keep: Boolean): TagRemoval? {
        val group = groups.find { it.id == groupId } ?: return null
        if (keep && target == null) return null
        if (!keep && references(groupId, tag).isNotEmpty()) return null
        if (tag != null && (tag == UNGROUPED || tag !in group.tags)) return null
        if (target != null && (tag == null || target == tag || target == UNGROUPED || target !in group.tags)) return null
        val next = when {
            tag == null -> groups.filterNot { it.id == groupId }
            keep -> groups
            else -> groups.map { if (it.id == groupId) it.copy(tags = it.tags - tag) else it }
        }
        val category = groupId == PickerAxis.GROUP.id
        if (category && target != null && categoryTaken(group.tags.getValue(target), target)) return null
        val replacing = if (category && keep && tag != null)
            dishes.filter { tag in it.ids }.mapTo(hashSetOf()) { it.key.first } else null
        val removed = when {
            tag != null -> setOf(tag)
            category -> group.tags.keys + copies.flatMap { menu -> menu.categories.map { it.id } }
            else -> group.tags.keys
        }
        var problem: String? = null
        val result = apply(next, rewrite = { menu, dish ->
            val ids = menu.tagsOf(dish)
            val common = when {
                tag == null -> dish.withoutGroup(group)
                tag !in ids -> dish
                else -> {
                    val after = if (target == null) ids - tag else (ids - tag) + target
                    menu.withTags(dish, after).personalTag(groupId)
                }
            }
            val updated = common.rewriteVariantTags(removed, target)
            if (updated !== common && problem == null) {
                menu.rewriteProblem(dish, updated)?.let { error ->
                    problem = dishes.first { it.key.first == menu.id && it.dish == dish }.locate(error)
                }
            }
            updated
        }) { menu ->
            if (!category || tag == null || menu.categories.none { it.id == tag } ||
                (replacing != null && menu.id !in replacing))
                return@apply menu
            val left = if (keep) menu else menu.copy(categories = menu.categories.filterNot { it.id == tag })
            if (target == null) left else left.includingCategory(target, group.tags.getValue(target))
        }
        return TagRemoval(result.takeIf { problem == null }, problem)
    }
}
