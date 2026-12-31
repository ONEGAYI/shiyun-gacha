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
    private val groups = buildList<String?> {
        if (plan.counts.isEmpty()) add(null)
        for ((id, count) in plan.counts) repeat(count.coerceAtLeast(0)) { add(id) }
    }
    private val labels = plan.counts.keys.associateWith { menu.partLabel(plan, it) }
    private val shared = plan.sameFacet?.let { key -> menu.tagFacets().find { it.id == key } }
    private val hasVariants = dishes.values.any { it.variants.isNotEmpty() }
    private val usePricesOrVariants = plan.budgetFen != null || hasVariants

    private fun part(key: String?) = when (key) {
        null -> TagRule()
        else -> plan.parts[key] ?: TagRule(all = setOf(key))
    }

    private fun sharedTags(tags: Set<String>): Set<String> {
        val facet = shared ?: return emptySet()
        return tags.filterTo(linkedSetOf()) { it != UNGROUPED && it in facet.tags }
    }

    // 无规格时每道菜只需投影一次；有规格时必须让同一行同时满足整餐和这份的条件。
    private val options: Map<String?, VariantRow> by lazy {
        val plain = if (hasVariants) null else dishes.mapValues { menu.optionsFor(it.value) }
        groups.distinct().associateWith { key ->
            val rule = part(key)
            if (plain != null) plain.filterValues {
                val tags = it.single().tags
                plan.whole.matches(tags) && rule.matches(tags)
            } else buildMap {
                for ((id, dish) in dishes) {
                    val rows = menu.drawingOptions(dish, plan.whole, rule)
                    if (rows.isNotEmpty()) put(id, rows)
                }
            }
        }
    }
    private val candidates by lazy { options.mapValues { it.value.keys.toList() } }
    private val sharedIds by lazy { dishes.mapValues { sharedTags(menu.tagsOf(it.value)) } }

    /** 一个范围是一家店（或指定组的一个真实值）；不要求同店时只有一个整池范围。 */
    private inner class Scope(val tag: String?, private val rows: Map<String?, List<String>>) {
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

        fun shop(): Map<String?, VariantRow> = if (tag == null) options else rows.mapValues { (key, ids) ->
            val row = options.getValue(key)
            ids.associateWith { id -> row.getValue(id).filter { tag in it.tags } }
        }
    }

    private val scopes by lazy {
        if (shared == null) listOf(Scope(null, candidates)) else {
            val byTag = linkedMapOf<String, MutableMap<String?, MutableList<String>>>()
            for ((row, ids) in candidates) for (id in ids) {
                val tags = if (hasVariants) options.getValue(row).getValue(id)
                    .flatMapTo(linkedSetOf()) { sharedTags(it.tags) } else sharedIds.getValue(id)
                for (tag in tags) {
                    val rows = byTag.getOrPut(tag) { mutableMapOf() }
                    rows.getOrPut(row) { mutableListOf() }.add(id)
                }
            }
            byTag.map { (tag, rows) -> Scope(tag, rows) }
        }
    }
    private val complete by lazy { scopes.filter { it.covered == groups.size } }
    private val solver by lazy {
        VariantDraw(groups, candidates, complete.map { it.shop() }, plan.budgetFen, rules.repeat)
    }

    private fun fits(allow: Boolean) = if (usePricesOrVariants) solver.fits(allow)
        else complete.any { allow || it.distinct == groups.size }

    private fun mayFill(allow: Boolean) = when (rules.repeat) {
        RepeatRule.NEVER -> false
        RepeatRule.ASK -> allow
        RepeatRule.FILL, RepeatRule.FREE -> true
    }

    /** 减份建议同样必须能在同一个范围里配齐。即使接受重复也凑不齐时不询问。 */
    fun shortage(allowRepeat: Boolean): Shortage? {
        if (groups.isEmpty() || plan.counts.values.any { it <= 0 }) return Shortage("请调整份数")
        if (plan.budgetFen != null && plan.budgetFen < 0) return Shortage("请调整整餐预算")
        if (!valid) return Shortage("原搭配的分类或标签已不可用，请调整条件")
        val allow = mayFill(allowRepeat)
        if (fits(allow)) return null
        val ask = rules.repeat == RepeatRule.ASK && !allow && fits(true)
        if (usePricesOrVariants && complete.isNotEmpty()) {
            if (ask && complete.any { it.distinct == groups.size })
                return Shortage("预算内只能配出有重复的菜，要再来一份吗？", mayRepeat = true)
            if (!ask && (rules.repeat != RepeatRule.NEVER || complete.any { it.distinct == groups.size }))
                return solver.priceShortage(allow)
        }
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
        val suggested = feasible.takeIf { counts ->
            counts.isNotEmpty() && (plan.budgetFen == null || Recipe(menu, plan.copy(
                counts = counts, parts = plan.parts.filterKeys { it in counts }), rules).fits(allow))
        }
        return Shortage(prefix + message, ask, suggested)
    }

    private fun seat(option: DishOption, group: String?): OrderSeat {
        val label = if (group != null) labels.getValue(group)
            else categories.entries.firstOrNull { it.key in option.tags }?.value ?: UNGROUPED
        return OrderSeat(group, label, option.dish.id, option.dish.name, option.model, option.photo,
            option.foodId, sharedTags(option.tags), option.variant?.id, option.label, option.priceFen)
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
        val selected = if (usePricesOrVariants) {
            if (!solver.fits(mayFill(allowRepeat))) return null
            solver.draw(random) { rank(it, recent, random) }
        } else {
            // 保留原抽取路径和随机序列，统一价只进入快照。
            val choices = choices(recent, random)
            val ids = if (rules.repeat == RepeatRule.FREE) choices.map { it.first() }
                else FeastDraw.fill(choices, mayFill(allowRepeat), random) ?: return null
            ids.mapIndexed { i, id -> options.getValue(groups[i]).getValue(id).single() }
        }
        return TableOrder(menu.id, menu.name, menu.meal, plan, selected.mapIndexed { i, row -> seat(row, groups[i]) })
    }

    /** 其余格只认开出时的标签和价格，不重新查询菜单，也不因别格的条件失效而拒绝单换。 */
    private fun replacements(
        order: TableOrder, index: Int, allowRepeat: Boolean, variant: Boolean,
    ): VariantRow {
        if (order.menuId != menu.id) return emptyMap()
        val old = order.seats.getOrNull(index) ?: return emptyMap()
        if (!valid && !menu.supports(plan.copy(
                counts = plan.counts.filterKeys { it == old.groupId },
                parts = plan.parts.filterKeys { it == old.groupId }))) return emptyMap()
        val rows = if (variant) {
            val dish = dishes[old.dishId]?.takeIf { it.variants.isNotEmpty() } ?: return emptyMap()
            mapOf(dish.id to menu.drawingOptions(dish, plan.whole, part(old.groupId), changeVariant = true))
        } else options[old.groupId] ?: return emptyMap()
        val common = shared?.tags?.keys?.toMutableSet()
        var balance = order.plan.budgetFen
        for ((i, seat) in order.seats.withIndex()) if (i != index) {
            if (common != null) {
                common.retainAll(seat.sharedTags)
                if (common.isEmpty()) return emptyMap()
            }
            if (balance != null) {
                val cost = seat.priceFen ?: return emptyMap()
                if (cost < 0 || cost > balance) return emptyMap()
                balance -= cost
            }
        }
        val room = balance
        val available = buildMap {
            for ((id, choices) in rows) {
                if (!variant && id == old.dishId) continue
                val possible = choices.filter { row ->
                    (!variant || row.variant?.id != old.variantId) &&
                        (common == null || row.tags.any { it != UNGROUPED && it in common }) &&
                        (room == null || row.priceFen?.let { it in 0..room } == true)
                }
                if (possible.isNotEmpty()) put(id, possible)
            }
        }
        if (variant || rules.repeat == RepeatRule.FREE) return available
        val fresh = available.filterKeys { dishes.getValue(it) !in order }
        return if (fresh.isEmpty() && mayFill(allowRepeat)) available else fresh
    }

    fun alternatives(order: TableOrder, index: Int, allowRepeat: Boolean): List<String> =
        replacements(order, index, allowRepeat, variant = false).keys.toList()

    fun swap(
        order: TableOrder, index: Int, allowRepeat: Boolean, recent: Set<String>, random: Random,
    ): TableOrder? {
        val rows = replacements(order, index, allowRepeat, variant = false)
        val id = rank(rows.keys.toList(), recent, random).firstOrNull() ?: return null
        return replace(order, index, rows.getValue(id), random)
    }

    fun canChangeVariant(order: TableOrder, index: Int) =
        replacements(order, index, allowRepeat = false, variant = true).isNotEmpty()

    fun changeVariant(order: TableOrder, index: Int, random: Random): TableOrder? {
        val rows = replacements(order, index, allowRepeat = false, variant = true)
        return replace(order, index, rows.values.singleOrNull() ?: return null, random)
    }

    private fun replace(order: TableOrder, index: Int, rows: List<DishOption>, random: Random): TableOrder {
        val seats = order.seats.toMutableList()
        seats[index] = seat(rows.singleOrNull() ?: rows.random(random), seats[index].groupId)
        return TableOrder(order.menuId, order.pool, order.meal, order.plan, seats)
    }
}
