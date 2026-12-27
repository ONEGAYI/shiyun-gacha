package com.suian.shiyungacha

import kotlin.math.ln
import kotlin.random.Random

internal object FeastDraw {
    fun deal(pools: List<List<String>>, allow: Boolean, random: Random): List<String>? {
        if (pools.isEmpty() || pools.any { it.isEmpty() }) return null
        val choices = pools.map { it.distinct().shuffled(random) }
        return fill(choices, allow, random)
    }

    /** 候选顺序只决定同样可行的解之间的偏好。先最大匹配，再给确实缺的格补重复。 */
    fun fill(choices: List<List<String>>, allow: Boolean, random: Random): List<String>? {
        val wall = match(choices, choices.indices.shuffled(random))
        if (!allow && wall.any { it == null }) return null
        return choices.mapIndexed { slot, menu -> wall[slot] ?: menu.firstOrNull() ?: return null }
    }

    fun match(choices: List<List<String>>, order: List<Int>): List<String?> {
        val wall = MutableList<String?>(choices.size) { null }
        val owner = mutableMapOf<String, Int>()

        // 沿「格 → 候选 → 占用它的格」找空闲单品。找到后倒着挪位，避免抢走别格的唯一选择。
        fun assign(start: Int) {
            val queue = ArrayDeque<Int>()
            val from = mutableMapOf<String, Int>()
            queue.addLast(start)
            while (queue.isNotEmpty()) {
                val slot = queue.removeFirst()
                for (dish in choices[slot]) {
                    if (dish in from) continue
                    from[dish] = slot
                    val occupied = owner[dish]
                    if (occupied != null) {
                        queue.addLast(occupied)
                        continue
                    }
                    var next = dish
                    while (true) {
                        val target = from.getValue(next)
                        val displaced = wall[target]
                        wall[target] = next
                        owner[next] = target
                        next = displaced ?: return
                    }
                }
            }
        }

        for (slot in order) assign(slot)
        return wall
    }

    /** 每道菜独立按权重抽一个到达时间，后一名是第一名被其他格占用时的候补。 */
    fun rank(ids: List<String>, recent: Set<String>, reduction: Int, random: Random): List<String> {
        if (recent.isEmpty() || reduction <= 0) return ids.shuffled(random)
        val reduced = (100 - reduction.coerceAtMost(99)) / 100.0
        return ids.map { id ->
            val weight = if (id in recent) reduced else 1.0
            id to -ln(1.0 - random.nextDouble()) / weight
        }.sortedBy { it.second }.map { it.first }
    }

    fun swap(
        pools: List<List<String>>,
        wall: List<String>,
        index: Int,
        allow: Boolean,
        random: Random
    ): String? {
        if (pools.size != wall.size || index !in wall.indices) return null
        val alternatives = pools[index].distinct().filterNot { it == wall[index] }
        val used = wall.toSet()
        return alternatives.filterNot { it in used }.randomOrNull(random)
            ?: if (allow) alternatives.randomOrNull(random) else null
    }
}
