package com.suian.shiyungacha

import kotlin.random.Random

/** 菜单按稳定 ID 参与抽取。口味、模型、照片和名称都不增加一个单品的机会。 */
internal class Recipe(
    private val menu: MealMenu,
    private val plan: Combination,
    private val rules: TableRules,
) {
    private val categories = menu.categories.associate { it.id to it.name }
    private val dishes = menu.dishes.associateBy { it.id }
    private val groups = buildList<String?> {
        if (plan.counts.isEmpty()) add(null)
        for ((id, count) in plan.counts) repeat(count.coerceAtLeast(0)) { add(id) }
    }
    private val candidates = groups.distinct().associateWith { id ->
        when {
            id == null -> dishes.keys.toList()
            id !in categories -> emptyList()
            else -> dishes.values.filter { dish ->
                id in dish.groups || (id == "未分类" && dish.groups.isEmpty())
            }.map { it.id }
        }
    }
    private val pools = groups.map { candidates.getValue(it) }

    private fun mayFill(allow: Boolean) = when (rules.repeat) {
        RepeatRule.NEVER -> false
        RepeatRule.ASK -> allow
        RepeatRule.FILL, RepeatRule.FREE -> true
    }

    /** 先保留种类，再保留加份。建议只减掉最大匹配中确实配不上的格，不自动应用。 */
    fun shortage(allowRepeat: Boolean): Shortage? {
        if (groups.isEmpty() || plan.counts.values.any { it <= 0 }) return Shortage("请调整份数")
        if (groups.first() == null) return if (dishes.isEmpty()) Shortage("请先加一道菜") else null
        val missing = groups.filter { candidates.getValue(it).isEmpty() }.toSet()
        val counts = plan.counts
        val feasible = if (mayFill(allowRepeat)) {
            if (missing.isEmpty()) return null
            counts.filterKeys { it !in missing }
        } else {
            val seen = mutableSetOf<String?>()
            val first = groups.map { seen.add(it) }
            val order = groups.indices.sortedWith(compareBy({ !first[it] }, { pools[it].size }))
            val matched = FeastDraw.match(pools, order)
            if (matched.none { it == null }) return null
            groups.filterIndexed { i, _ -> matched[i] != null }.filterNotNull().groupingBy { it }.eachCount()
        }
        val message = counts.mapNotNull { (id, count) ->
            val gap = count - (feasible[id] ?: 0)
            when {
                gap == 0 -> null
                id !in categories -> "原分类已删除，请调整份数"
                id in missing -> "${categories[id]}还没有菜"
                else -> "缺 ${gap} 种${categories[id]}"
            }
        }.joinToString("，")
        return Shortage(message, missing.isEmpty() && rules.repeat == RepeatRule.ASK,
            feasible.takeIf { it.isNotEmpty() })
    }

    private fun seat(id: String, group: String?): OrderSeat {
        val dish = dishes.getValue(id)
        val category = group ?: categories.keys.firstOrNull { it in dish.groups } ?: "未分类"
        return OrderSeat(group, categories[category] ?: "未分类", id, dish.name, dish.model, dish.photo, dish.foodId)
    }

    private fun rank(ids: List<String>, recent: Set<String>, random: Random) =
        FeastDraw.rank(ids, recent, if (rules.recent) rules.reduction else 0, random)

    fun draw(
        allowRepeat: Boolean = false,
        recent: Set<String> = emptySet(),
        random: Random = Random.Default,
    ): TableOrder? {
        if (plan.counts.values.any { it <= 0 } || pools.any { it.isEmpty() }) return null
        val choices = pools.map { rank(it, recent, random) }
        val ids = if (rules.repeat == RepeatRule.FREE) choices.map { it.first() }
            else FeastDraw.fill(choices, mayFill(allowRepeat), random) ?: return null
        return TableOrder(menu.id, menu.name, menu.meal, plan.name, ids.mapIndexed { i, id -> seat(id, groups[i]) })
    }

    /** 换菜时其余格锁定；整个墙的匹配短缺不能挡住仍可单换的格。 */
    fun alternatives(order: TableOrder, index: Int, allowRepeat: Boolean): List<String> {
        if (order.menuId != menu.id) return emptyList()
        val old = order.seats.getOrNull(index) ?: return emptyList()
        val options = candidates[old.groupId].orEmpty().filterNot { id ->
            if (old.foodId == null) old.dishId == id else old.foodId == dishes.getValue(id).foodId
        }
        if (rules.repeat == RepeatRule.FREE) return options
        val fresh = options.filterNot { dishes.getValue(it) in order }
        return if (fresh.isEmpty() && mayFill(allowRepeat)) options else fresh
    }

    fun swap(
        order: TableOrder, index: Int, allowRepeat: Boolean, recent: Set<String>, random: Random,
    ): TableOrder? {
        val id = rank(alternatives(order, index, allowRepeat), recent, random).firstOrNull() ?: return null
        val seats = order.seats.toMutableList()
        seats[index] = seat(id, seats[index].groupId)
        return TableOrder(order.menuId, order.pool, order.meal, order.preset, seats)
    }
}
