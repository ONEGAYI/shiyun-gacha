package com.suian.shiyungacha

import java.math.BigInteger
import java.math.BigInteger.ZERO

/**
 * 一家店内的最低价匹配。先为每格预留其最低单价；想至少吃到 k 种菜，只需把
 * k 个不同单品分给 k 格，付对应差价，其余格仍可吃最便宜的。反过来，任一桌
 * 都能从每种菜里各取一格得到这个匹配。于是逐次增广就能精确找到预算内最多种数。
 *
 * 同价目表的格共用一行及份数，只建「行—单品」边。不展开规格组合，也不按预算分数建表。
 * 单价是 Long，整桌的最低价和挪位途中的差额可能越界，内部用整数宽算。
 */
internal class BudgetMatch private constructor(
    private val graph: Graph,
    private val remaining: IntArray,
    private val owner: MutableMap<String, Int>,
    private val items: Array<MutableSet<String>>,
    initial: BigInteger,
    count: Int,
) {
    private class Graph(prices: List<Map<String, Long>>) {
        val rows = prices.distinct()
        private val indices = rows.withIndex().associate { it.value to it.index }
        val slots = prices.map { indices.getValue(it) }
        private val low = rows.map { it.values.min() }
        val base = slots.sumOf { BigInteger.valueOf(low[it]) }
        val extra = rows.mapIndexed { i, row -> row.mapValues { BigInteger.valueOf(it.value - low[i]) } }
        val buyers = mutableMapOf<String, MutableList<Int>>().apply {
            for ((i, row) in rows.withIndex()) for (id in row.keys) getOrPut(id) { mutableListOf() }.add(i)
        }
    }

    // 除了普通行，再用两个节点表示空闲菜和空闲份数。已经抽定的菜从匹配里移走。
    private val free = graph.rows.size
    private val source = free + 1
    var total = initial
        private set
    var distinct = count
        private set

    constructor(prices: List<Map<String, Long>>) : this(Graph(prices))
    private constructor(graph: Graph) : this(graph,
        IntArray(graph.rows.size).also { for (row in graph.slots) it[row]++ },
        mutableMapOf(), Array(graph.rows.size + 1) { mutableSetOf() }, graph.base, 0) {
        items[free].addAll(graph.buyers.keys)
    }

    fun copy() = BudgetMatch(graph, remaining.copyOf(), owner.toMutableMap(),
        Array(items.size) { items[it].toMutableSet() }, total, distinct)

    private fun move(id: String, to: Int) {
        items[owner[id] ?: free].remove(id)
        if (to != source) items[to].add(id)
        owner[id] = to
    }

    /** 反向求通往目标行的最小补差，一次遍历给所有候选定价。撤销一条已选边退还原差价，
     * 因而边权可能为负；当前匹配已是同种数下的最低价，不会有负环。 */
    private inner class Paths(end: Int) {
        val cost = arrayOfNulls<BigInteger>(source + 1)
        private val next = IntArray(cost.size) { -1 }
        private val via = arrayOfNulls<String>(cost.size)

        init {
            val queue = ArrayDeque<Int>()
            val queued = BooleanArray(cost.size)
            fun relax(from: Int, to: Int, value: BigInteger, id: String? = null) {
                val before = cost[from]
                if (before != null && value >= before) return
                cost[from] = value
                next[from] = to
                via[from] = id
                if (!queued[from]) queue.addLast(from)
                queued[from] = true
            }
            relax(end, -1, ZERO)
            while (queue.isNotEmpty()) {
                val to = queue.removeFirst()
                queued[to] = false
                val tail = cost[to]!!
                if (to == source) {
                    for (i in remaining.indices) if (items[i].isNotEmpty()) relax(i, to, tail)
                    continue
                }
                if (to != free && items[to].size < remaining[to]) relax(source, to, tail)
                for (id in items[to]) {
                    val refund = if (to == free) tail else tail - graph.extra[to].getValue(id)
                    if (to != free) relax(free, to, refund, id)
                    for (i in graph.buyers.getValue(id)) if (i != to && remaining[i] > 0) {
                        relax(i, to, refund + graph.extra[i].getValue(id), id)
                    }
                }
            }
        }

        fun apply(start: Int) {
            var row = start
            while (next[row] != -1) {
                via[row]?.let { move(it, row) }
                row = next[row]
            }
        }
    }

    fun maximize(limit: BigInteger?) {
        while (distinct < graph.slots.size) {
            val path = Paths(free)
            val extra = path.cost[source] ?: return
            if (limit != null && total + extra > limit) return
            path.apply(source)
            total += extra
            distinct++
        }
    }

    /** 固定本格时，其余格必须仍能凑出原目标。若菜被别行占用，沿最便宜的路挪回本行；
     * 若菜在前面已抽定，则只能用一个空闲份数。只在真正选中后才更新匹配。 */
    inner class Pick(slot: Int) {
        private val row = graph.slots[slot]
        private val paths = if (distinct > 0) Paths(row) else null

        private fun increase(id: String): BigInteger? {
            val extra = graph.extra[row][id] ?: return null
            if (paths == null) return extra
            val from = owner[id] ?: free
            val shift = paths.cost[from] ?: return null
            return extra + shift - if (from < free) graph.extra[from].getValue(id) else ZERO
        }

        fun fits(id: String, limit: BigInteger?): Boolean {
            val delta = increase(id) ?: return false
            return limit == null || total + delta <= limit
        }

        fun take(id: String) {
            total += requireNotNull(increase(id))
            if (paths != null) {
                val from = owner[id] ?: free
                paths.apply(from)
                if (from != source) {
                    move(id, source)
                    distinct--
                }
            }
            remaining[row]--
        }
    }
}
