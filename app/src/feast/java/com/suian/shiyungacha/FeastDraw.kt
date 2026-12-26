package com.suian.shiyungacha

import kotlin.random.Random

internal object FeastDraw {
    fun deal(pools: List<List<String>>, allow: Boolean, random: Random): List<String>? {
        if (pools.isEmpty() || pools.any { it.isEmpty() }) return null
        val choices = pools.map { it.distinct().shuffled(random) }
        val wall = arrayOfNulls<String>(pools.size)
        val owner = mutableMapOf<String, Int>()

        // 沿「格 → 候选 → 占用它的格」找空闲单品。找到后倒着挪位，避免抢走别格的唯一选择。
        fun match(start: Int): Boolean {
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
                        next = displaced ?: return true
                    }
                }
            }
            return false
        }

        for (slot in choices.indices.shuffled(random)) {
            if (!match(slot) && !allow) return null
        }
        // 先完成最大匹配，只为剩下的格补重复份。每格候选已独立洗牌。
        return choices.mapIndexed { slot, menu -> wall[slot] ?: menu.first() }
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
