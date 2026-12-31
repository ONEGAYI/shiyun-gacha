package com.suian.shiyungacha

import java.math.BigInteger
import kotlin.random.Random

/** 一个条件行中，单品 ID 对应的全部真实规格。 */
internal typealias VariantRow = Map<String, List<DishOption>>

/** 先在所有可行店铺之间按单品抽签，整桌单品确定后才逐格选规格。 */
internal class VariantDraw(
    private val groups: List<String?>,
    private val candidates: Map<String?, List<String>>,
    shops: List<Map<String?, VariantRow>>,
    private val budget: Long?,
    private val repeat: RepeatRule,
) {
    private val limit = budget?.let(BigInteger::valueOf)
    private val markets = shops.map(::Market)

    private inner class Market(val options: Map<String?, VariantRow>) {
        // 一个单品先以该店符合条件的最低价占位；不限预算时价格不参与判定。
        val prices = options.mapValues { (_, row) ->
            buildMap {
                for ((id, choices) in row) {
                    val minimum = if (budget == null) 0L else choices.mapNotNull { it.priceFen }.minOrNull()
                    if (minimum != null) put(id, minimum)
                }
            }
        }
        val match = if (prices.values.any { it.isEmpty() }) null
            else BudgetMatch(groups.map { prices.getValue(it) })
        val floor = match?.total
        val missing get() = options.values.any { row -> row.values.any { choices ->
            choices.any { it.priceFen == null }
        } }

        init {
            if (match != null && repeat != RepeatRule.FREE && (limit == null || match.total <= limit))
                match.maximize(limit)
        }

        fun distinctFloor(): BigInteger? {
            val full = match?.copy() ?: return null
            full.maximize(null)
            return full.total.takeIf { full.distinct == groups.size }
        }
    }

    private val affordable = markets.filter { it.floor != null && (limit == null || it.floor <= limit) }
    private val best = affordable.maxOfOrNull { it.match!!.distinct }
    private val finalists = affordable.filter { it.match!!.distinct == best }

    fun fits(allowRepeat: Boolean) = best != null && (allowRepeat || best == groups.size)

    /** 已排除条件缺项和「征求同意后即可开席」的情况。 */
    fun priceShortage(allowRepeat: Boolean): Shortage {
        if (markets.any { it.missing })
            return Shortage("部分符合条件的菜或规格未标价，请先补价或取消预算", needsPricing = true)
        val strict = if (allowRepeat) null else markets.mapNotNull { it.distinctFloor() }.minOrNull()
        val minimum = strict ?: markets.minOf { it.floor!! }
        fun money(value: BigInteger) = if (value.bitLength() <= 63) formatFen(value.toLong())
            else "¥" + value.toBigDecimal(2).toPlainString()
        return Shortage("这餐至少需要${money(minimum)}，还差${money(minimum - limit!!)}")
    }

    private inner class Table(val market: Market) {
        val match = market.match!!.copy()
        var upgrades = 0L

        fun options(key: String?, id: String): List<DishOption> {
            val choices = market.options.getValue(key).getValue(id)
            if (budget == null) return choices
            val minimum = market.prices.getValue(key).getValue(id)
            val room = budget - match.total.toLong() - upgrades
            return choices.filter { option -> option.priceFen?.let { it - minimum <= room } == true }
        }

        fun select(key: String?, id: String, choice: DishOption): Boolean {
            if (choice !in options(key, id)) return false
            if (budget != null) upgrades += choice.priceFen!! - market.prices.getValue(key).getValue(id)
            return true
        }
    }

    fun draw(random: Random, rank: (List<String>) -> List<String>): List<DishOption> {
        val tables = finalists.map(::Table).toMutableList()
        val ids = Array(groups.size) { "" }
        val order = groups.indices.shuffled(random)
        for (slot in order) {
            val paths = tables.associateWith { it.match.Pick(slot) }
            val feasible = candidates.getValue(groups[slot]).filter { id ->
                paths.values.any { it.fits(id, limit) }
            }
            val id = rank(feasible).first()
            ids[slot] = id
            tables.removeAll { table ->
                val pick = paths.getValue(table)
                if (!pick.fits(id, limit)) true else {
                    pick.take(id)
                    false
                }
            }
        }

        val result = arrayOfNulls<DishOption>(groups.size)
        for (slot in order) {
            val key = groups[slot]
            val id = ids[slot]
            val choices = tables.flatMap { it.options(key, id) }.distinctBy { it.variant?.id }
            val choice = choices.singleOrNull() ?: choices.random(random)
            result[slot] = choice
            tables.removeAll { !it.select(key, id, choice) }
        }
        return result.map { it!! }
    }
}
