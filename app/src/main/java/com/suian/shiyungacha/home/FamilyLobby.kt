package com.suian.shiyungacha

import java.util.UUID

internal const val POOL_NAME_LIMIT = 8

internal fun currentMeal(hour: Int) = when (hour) {
    in 0..10 -> Meal.BREAKFAST
    in 11..16 -> Meal.LUNCH
    else -> Meal.DINNER
}

internal fun categoriesFor(meal: Meal): List<MenuCategory> {
    val names = if (meal == Meal.BREAKFAST)
        listOf("主食", "点心", "粥汤", "蛋品", "饮品", "未分类")
    else listOf("主食", "主菜", "配菜", "汤羹", "饮品", "未分类")
    return names.map { MenuCategory(it, it) }
}

internal val Combination.portions: Int
    get() = if (counts.isEmpty()) 1 else counts.values.sum()

internal val MealMenu.defaultCombination: Combination
    get() = presets.firstOrNull { it.name == selected } ?: Combination()

/** 区分“从所有菜任选一份”和“各类还没填份数”。关面板丢弃，意外中断保留。 */
internal data class PortionEdit(
    val single: Boolean,
    val counts: Map<String, Int>,
    val allowRepeat: Boolean = false,
    val name: String = "", // 正在输入的新名称，和当前选中的常用搭配分开
    val preset: String? = null,
    val whole: TagRule = TagRule(),
    val parts: Map<String, TagRule> = emptyMap(),
    val sameFacet: String? = null,
    val budgetFen: Long? = null,
) {
    val combination get(): Combination {
        val portions = if (single) emptyMap() else counts.filterValues { it > 0 }
        return Combination(preset.orEmpty(), portions, whole, parts.filterKeys { it in portions }, sameFacet, budgetFen)
    }
    val amount get() = if (single) 1 else counts.values.sum()
    fun adjust(id: String, value: Int): PortionEdit = copy(single = false, allowRepeat = false, preset = null,
        counts = if (value > 0) counts + (id to value) else counts - id,
        parts = if (value > 0) parts else parts - id)

    companion object {
        fun from(plan: Combination, allow: Boolean = false) =
            PortionEdit(plan.counts.isEmpty(), plan.counts, allow, preset = plan.name.takeIf { it.isNotBlank() },
                whole = plan.whole, parts = plan.parts, sameFacet = plan.sameFacet, budgetFen = plan.budgetFen)
    }
}


/** 旧版首页可能把已在草稿移除的搭配名或分类引用同步回来。仅修草稿，不改已保存的菜单。 */
internal fun EditBasket.restorePresets(): EditBasket {
    val valid = menu.presets.filter(menu::supports)
    val selected = menu.selected?.takeIf { name -> valid.any { it.name == name } }
    if (valid.size == menu.presets.size && selected == menu.selected) return this
    val repaired = menu.copy(presets = valid, selected = selected)
    return if (plan == menu.defaultCombination && !menu.supports(plan))
        copy(menu = repaired, plan = repaired.defaultCombination, allowRepeat = false)
    else copy(menu = repaired)
}

/** 三个镜头位永远对应三餐。菜单和草稿按稳定 ID 索引，不用可移位的页码。 */
internal data class FamilyLobby(
    val menus: List<MealMenu> = emptyList(),
    val meal: Meal = Meal.BREAKFAST,
    val choices: Map<Meal, String> = emptyMap(),
    val drafts: Map<String, EditBasket> = emptyMap(),
    val tuning: Map<String, PortionEdit> = emptyMap(),
    val archive: Set<String> = emptySet(),
    val quality: Quality = Quality.AUTO,
    val rules: TableRules = TableRules(),
    val tagLibrary: List<DishFacet> = emptyList(),
    val seenDefinitions: Set<String> = emptySet(),
) {
    val scenes get() = Meal.entries
    val here get() = menus.filter { it.meal == meal && it.id !in archive }
    val oldMenus get() = menus.filter { it.meal == meal && it.id in archive }
    val active: MealMenu? get() {
        val available = here
        return available.find { it.id == choices[meal] } ?: available.firstOrNull()
    }
    val latestDraft get() = drafts.values.lastOrNull { it.menu.meal == meal }
    val action get() = if (active?.dishes.isNullOrEmpty()) "挑几道" + meal.title else "今天吃什么"

    fun choose(id: String): FamilyLobby {
        val target = menus.find { it.id == id && id !in archive } ?: return this
        return copy(meal = target.meal, choices = choices + (target.meal to id))
    }

    fun pickPreset(name: String?): FamilyLobby {
        val target = active ?: return this
        if (name != null && target.presets.none { it.name == name }) return this
        return updatePresets(target.copy(selected = name)).copy(tuning = tuning - target.id)
    }

    /** 首页只改动常用搭配。同步同一菜单的旧草稿时不回写菜品，也不抹掉临时份数。 */
    fun updatePresets(next: MealMenu): FamilyLobby {
        val previous = menus.first { it.id == next.id }
        val updated = copy(menus = menus.map { if (it.id == next.id) next else it })
        val draft = drafts[next.id] ?: return updated
        // 已在草稿里删掉的分类，不能再被首页的同名搭配引用。
        val changes = next.presets.filter { it !in previous.presets && draft.menu.supports(it) }
        val removed = previous.presets.map { it.name } - next.presets.map { it.name }.toSet()
        val keep = draft.menu.presets.filterNot { saved ->
            saved.name in removed || changes.any { it.name == saved.name }
        }
        val presets = keep + changes
        val selected = when {
            next.selected == null || presets.any { it.name == next.selected } -> next.selected
            else -> draft.menu.selected?.takeIf { name -> presets.any { it.name == name } }
        }
        val merged = draft.menu.copy(presets = presets, selected = selected)
        val follows = draft.plan == previous.defaultCombination
        val sync = draft.copy(menu = merged, plan = if (follows) merged.defaultCombination else draft.plan,
            allowRepeat = !follows && draft.allowRepeat)
        return updated.copy(drafts = drafts + (next.id to sync))
    }

    fun begin(newMenu: Boolean = false, id: String? = null): EditBasket {
        if (id != null) drafts[id]?.let { return it }
        val target = when {
            id != null -> menus.find { it.id == id && it.meal == meal }
            newMenu -> null
            else -> active
        }
        if (target != null) return drafts[target.id] ?: EditBasket(target, target.defaultCombination)
        val started = drafts.values.lastOrNull { d -> d.menu.meal == meal && menus.none { it.id == d.menu.id } }
        if (started != null) return started
        val base = meal.title + "菜单"
        var name = base
        var index = 2
        while (menus.any { it.meal == meal && it.name == name }) name = base + index++
        val catalog = tagLibrary.find { it.id == PickerAxis.GROUP.id }
        val initial = categoriesFor(meal).filter { category ->
            category.id !in seenDefinitions || category.id in catalog?.tags.orEmpty()
        }
        val created = MealMenu(UUID.randomUUID().toString(), meal, name, initial)
        return EditBasket(bindLibrary(created), Combination())
    }

    fun edit(value: EditBasket) = copy(drafts = (drafts - value.menu.id) + (value.menu.id to value))

    fun tune(key: String, edit: PortionEdit?) =
        copy(tuning = if (edit == null) tuning - key else tuning + (key to edit))

    fun cancel(id: String) = copy(drafts = drafts - id, tuning = tuning - editorKey(id))

    fun save(menu: MealMenu): FamilyLobby {
        val updated = if (menus.any { it.id == menu.id })
            menus.map { if (it.id == menu.id) menu else it } else menus + menu
        return cancel(menu.id).copy(menus = updated, meal = menu.meal,
            choices = choices + (menu.meal to menu.id), archive = archive - menu.id)
    }

    fun delete(id: String) = cancel(id).copy(menus = menus.filterNot { it.id == id },
        choices = choices.filterValues { it != id }, archive = archive - id, tuning = tuning - editorKey(id) - id)

    companion object {
        fun editorKey(id: String) = "edit:$id"

        // 旧包把样例与用户的选择放在同一张表。只把原位、原名、原顺序均吻合的
        // 无来源行留作旧版菜单，不丢弃内容；用户自己建过的同名 v2 菜单照常开抽。
        fun upgrade(old: MenuBook, catalog: List<Food>, unreviewed: Set<Int>?): FamilyLobby {
            val models = catalog.associateBy(Food::title)
            val rows = old.pools.mapIndexed { i, pool ->
                val dishes = pool.dishes.mapIndexed { j, name ->
                    val key = models[name]?.key
                    MenuDish(key?.takeIf { pool.dishes.indexOf(name) == j } ?: "old-$i-$j", name, key, setOf("未分类"))
                }
                MealMenu("legacy-$i", pool.meal, pool.name, categoriesFor(pool.meal), dishes).uniqueDishNames()
            }
            val reserved = old.pools.indices.filter { i ->
                val pool = old.pools[i]
                val original = when (i) {
                    0 -> pool.meal == Meal.BREAKFAST && (pool.dishes == listOf("茶叶蛋") ||
                        (catalog.size == 20 && pool.dishes == catalog.map(Food::title)))
                    1 -> pool.meal == Meal.LUNCH && pool.dishes == listOf("番茄鸡蛋面","红烧牛肉饭","三鲜饺子")
                    2 -> pool.meal == Meal.DINNER && pool.dishes == listOf("清蒸鲈鱼","宫保鸡丁","砂锅豆腐")
                    else -> false
                }
                original && pool.name == pool.meal.title && !old.canChooseScene(i) &&
                    (unreviewed == null || i in unreviewed)
            }.mapTo(mutableSetOf()) { rows[it].id }
            val selected = old.pages.getOrNull(old.page)?.meal ?: Meal.BREAKFAST
            val book = FamilyLobby(rows, selected, archive = reserved, quality = old.quality)
            return rows.getOrNull(old.page)?.let { book.choose(it.id) } ?: book
        }
    }
}
