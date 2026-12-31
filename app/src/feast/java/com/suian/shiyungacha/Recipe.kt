package com.suian.shiyungacha

import kotlin.random.Random

/** 先筛整餐，再筛每一行；一个单品命中多个标签也只在每行占一个候选。 */
internal class Recipe(
    private val menu: MealMenu,
    private val plan: Combination,
    private val rules: TableRules,
) {
    private val categories = menu.categories.associate { it.id to it.name }
    private val dishes = menu.dishes.associateBy { it.id }
    private val valid = menu.supports(plan)
    private val tags = dishes.mapValues { (_, dish) -> menu.tagsOf(dish) }
    private val groups = buildList<String?> {
        if (plan.counts.isEmpty()) add(null)
        for ((id, count) in plan.counts) repeat(count.coerceAtLeast(0)) { add(id) }
    }
    private val labels = plan.counts.keys.associateWith { menu.partLabel(plan, it) }
    private val eligible = tags.filterValues(plan.whole::matches).keys
    private val shared = plan.sameFacet?.let { key -> menu.tagFacets().find { it.id == key } }
    private val sharedIds = shared?.let { facet ->
        tags.mapValues { (_, ids) -> ids.filterTo(linkedSetOf()) { it != UNGROUPED && it in facet.tags } }
    }.orEmpty()
    private val candidates = groups.distinct().associateWith { key ->
        if (key == null) eligible.toList() else {
            val part = plan.parts[key]
            eligible.filter { id ->
                val ids = tags.getValue(id)
                part?.matches(ids) ?: (key in ids)
            }
        }
    }

    /** 一个范围是一家店（或指定组的一个真实值）；不要求同店时只有一个整池范围。 */
    private inner class Scope(val tag: String?, rows: Map<String?, List<String>>) {
        val pools = groups.map { rows[it].orEmpty() }
        val covered = pools.count { it.isNotEmpty() }
        val matched by lazy {
            // 缩减建议优先保住每行第一份，再保留加份；同一优先级先配选择少的行。
            val seen = mutableSetOf<String?>()
            val first = groups.map { seen.add(it) }
            val order = groups.indices.sortedWith(compareBy({ !first[it] }, { pools[it].size }))
            FeastDraw.match(pools, order)
        }
        val distinct by lazy { matched.count { it != null } }
    }

    private val scopes by lazy {
        if (shared == null) listOf(Scope(null, candidates)) else {
            val byTag = linkedMapOf<String, MutableMap<String?, MutableList<String>>>()
            for ((row, ids) in candidates) for (id in ids) for (tag in sharedIds.getValue(id)) {
                val rows = byTag.getOrPut(tag) { mutableMapOf() }
                rows.getOrPut(row) { mutableListOf() }.add(id)
            }
            byTag.map { (tag, rows) -> Scope(tag, rows) }
        }
    }
    private val complete by lazy { scopes.filter { it.covered == groups.size } }

    private fun mayFill(allow: Boolean) = when (rules.repeat) {
        RepeatRule.NEVER -> false
        RepeatRule.ASK -> allow
        RepeatRule.FILL, RepeatRule.FREE -> true
    }

    /** 减份建议同样必须能在同一个范围里配齐。即使接受重复也凑不齐时不询问。 */
    fun shortage(allowRepeat: Boolean): Shortage? {
        if (groups.isEmpty() || plan.counts.values.any { it <= 0 }) return Shortage("请调整份数")
        if (!valid) return Shortage("原搭配的分类或标签已不可用，请调整条件")
        val allow = mayFill(allowRepeat)
        if (complete.any { allow || it.distinct == groups.size }) return null
        if (dishes.isEmpty() && plan.counts.isEmpty()) return Shortage("请先加一道菜")
        if (scopes.isEmpty()) return Shortage("没有符合条件且标有「${shared?.name}」的菜")
        if (plan.counts.isEmpty()) return Shortage("没有符合整餐条件的菜")
        val nearest = scopes.maxBy { if (allow) it.covered else it.distinct }
        val feasible = groups.filterIndexed { i, _ ->
            if (allow) nearest.pools[i].isNotEmpty() else nearest.matched[i] != null
        }.filterNotNull().groupingBy { it }.eachCount()
        val prefix = when {
            shared == null -> ""
            complete.isEmpty() -> "无法在同一「${shared.name}」配齐。按「${shared.tags[nearest.tag]}」看，"
            else -> "同一「${shared.name}」内，"
        }
        val message = plan.counts.mapNotNull { (id, count) ->
            val gap = count - (feasible[id] ?: 0)
            when {
                gap == 0 -> null
                candidates.getValue(id).isEmpty() -> "「${labels[id]}」没有符合条件的菜"
                else -> "「${labels[id]}」缺 ${gap} 种菜"
            }
        }.joinToString("，")
        return Shortage(prefix + message, complete.isNotEmpty() && rules.repeat == RepeatRule.ASK,
            feasible.takeIf { it.isNotEmpty() })
    }

    private fun seat(id: String, group: String?): OrderSeat {
        val dish = dishes.getValue(id)
        val label = if (group != null) labels.getValue(group)
            else categories.entries.firstOrNull { it.key in dish.groups }?.value ?: UNGROUPED
        return OrderSeat(group, label, id, dish.name, dish.model, dish.photo, dish.foodId, sharedIds[id].orEmpty())
    }

    private fun rank(ids: List<String>, recent: Set<String>, random: Random) =
        FeastDraw.rank(ids, recent, if (rules.recent) rules.reduction else 0, random)

    /** 每道菜只排一次名。各店先比能配出几种菜，再比入选的单品名次，不抽店铺。 */
    private fun sharedDishes(recent: Set<String>, random: Random): Set<String> {
        // 反向匹配：按名次让菜找格。增广路可给前面的菜挪位，但不会把它挤出这一桌。
        val seats = mutableMapOf<String, MutableList<String>>()
        for ((index, key) in groups.withIndex()) {
            val slot = index.toString()
            for (id in candidates.getValue(key)) seats.getOrPut(id) { mutableListOf() }.add(slot)
        }
        val ranked = rank(seats.keys.toList(), recent, random)
        val byTag = complete.associate { it.tag to mutableListOf<Int>() }
        for ((index, id) in ranked.withIndex()) {
            for (tag in sharedIds.getValue(id)) byTag[tag]?.add(index)
        }

        val best = byTag.values.asSequence().distinct().map { ranks ->
            // 能去的格完全相同的菜，只有前「格数」名可能入选，避免大菜单逐道尝试挪位。
            val counts = mutableMapOf<List<String>, Int>()
            val contenders = ranks.filter { i ->
                val options = seats.getValue(ranked[i])
                val count = counts.getOrDefault(options, 0) + 1
                counts[options] = count
                count <= options.size
            }
            val slots = contenders.map { seats.getValue(ranked[it]) }
            val assigned = FeastDraw.match(slots, slots.indices.toList())
            contenders.filterIndexed { i, _ -> assigned[i] != null }
        }.minWith(compareByDescending<List<Int>> { it.size }.thenComparator { a, b ->
            a.indices.firstOrNull { a[it] != b[it] }?.let { a[it].compareTo(b[it]) } ?: 0
        })
        return best.mapTo(hashSetOf()) { ranked[it] }
    }

    private fun choices(recent: Set<String>, random: Random): List<List<String>> {
        if (shared == null) return complete.single().pools.map { rank(it, recent, random) }
        if (groups.size == 1) {
            val tagged = candidates.getValue(groups.single()).filter { sharedIds.getValue(it).isNotEmpty() }
            return listOf(rank(tagged, recent, random))
        }
        if (rules.repeat != RepeatRule.FREE) {
            val selected = sharedDishes(recent, random)
            // 只在已入选的菜里分格。若某空格还能选到别的菜，最大匹配本就会多配一种。
            return groups.map { key -> rank(candidates.getValue(key).filter { it in selected }, recent, random) }
        }
        // 自由重复每格独立排名。只收窄可行店铺的交集，不在一道菜的多家店之间抽签。
        val available = complete.mapNotNullTo(hashSetOf()) { it.tag }
        val ranked = groups.map { rank(candidates.getValue(it), recent, random) }
        for (slot in groups.indices.shuffled(random)) {
            if (available.size == 1) break
            val first = ranked[slot].first { id -> sharedIds.getValue(id).any { it in available } }
            available.retainAll(sharedIds.getValue(first))
        }
        val tag = available.first()
        return ranked.map { ids -> ids.filter { tag in sharedIds.getValue(it) } }
    }

    fun draw(
        allowRepeat: Boolean = false,
        recent: Set<String> = emptySet(),
        random: Random = Random.Default,
    ): TableOrder? {
        if (!valid || complete.isEmpty()) return null
        val choices = choices(recent, random)
        val ids = if (rules.repeat == RepeatRule.FREE) choices.map { it.first() }
            else FeastDraw.fill(choices, mayFill(allowRepeat), random) ?: return null
        return TableOrder(menu.id, menu.name, menu.meal, plan, ids.mapIndexed { i, id -> seat(id, groups[i]) })
    }

    /** 换菜时其余格锁定；整个墙的匹配短缺不能挡住仍可单换的格。 */
    fun alternatives(order: TableOrder, index: Int, allowRepeat: Boolean): List<String> {
        if (order.menuId != menu.id) return emptyList()
        val old = order.seats.getOrNull(index) ?: return emptyList()
        if (!valid && !menu.supports(plan.copy(
                counts = plan.counts.filterKeys { it == old.groupId },
                parts = plan.parts.filterKeys { it == old.groupId }))) return emptyList()
        // 其余格使用开出时的标签快照。只有一格时没有锁定项，可以改去另一家店。
        val common = shared?.tags?.keys?.toMutableSet()
        if (common != null) for ((i, seat) in order.seats.withIndex()) {
            if (i != index) common.retainAll(seat.sharedTags)
            if (common.isEmpty()) return emptyList()
        }
        val options = candidates[old.groupId].orEmpty().filter { id ->
            id != old.dishId && (common == null || sharedIds.getValue(id).any { it in common })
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
        return TableOrder(order.menuId, order.pool, order.meal, order.plan, seats)
    }
}
