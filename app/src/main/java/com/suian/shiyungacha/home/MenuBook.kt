package com.suian.shiyungacha

import kotlin.random.Random

internal fun String.singleLineName() = filterNot {
    it.isISOControl() || it == '\u2028' || it == '\u2029'
}

// Keep joiners and variation selectors inside emoji, but they cannot form a name alone.
private val visibleNamePart = Regex("""[\p{L}\p{N}\p{P}\p{S}]""")
internal fun String.hasVisibleName() = visibleNamePart.containsMatchIn(this)

internal data class Pool(val meal: Meal, val name: String, val dishes: List<String>)

internal data class MenuBook(
    val pools: List<Pool> = listOf(
        Pool(Meal.BREAKFAST, "早餐", listOf("茶叶蛋")),
        Pool(Meal.LUNCH, "午餐", listOf("番茄鸡蛋面", "红烧牛肉饭", "三鲜饺子")),
        Pool(Meal.DINNER, "晚餐", listOf("清蒸鲈鱼", "宫保鸡丁", "砂锅豆腐")),
    ),
    val page: Int = 0,
    val quality: Quality = Quality.AUTO,
) {
    val active get() = pools[page]

    fun canChooseScene(index: Int) = index in V1_FIXED_SCENE_COUNT..pools.size

    fun save(index: Int, pool: Pool): MenuBook {
        val edited = pools.toMutableList()
        if (index == pools.size) edited.add(pool) else edited[index] = pool
        return copy(pools = edited, page = index)
    }

    // One pool per line. Editor accepts only single-line names without controls.
    fun encode() = buildString {
        append("$page\t${quality.name}")
        for (pool in pools) {
            append('\n')
            append(pool.meal.name)
            append('\t')
            append(pool.name)
            for (dish in pool.dishes) {
                append('\t')
                append(dish)
            }
        }
    }

    companion object {
        // menu.v1 的前三个奖池固定场景；扩充场景列表不改变旧数据中的用户奖池起点。
        private const val V1_FIXED_SCENE_COUNT = 3

        fun decode(raw: String?): MenuBook {
            if (raw == null) return MenuBook()
            val lines = raw.split('\n')
            val (page, quality) = lines.first().split('\t')
            val pools = lines.drop(1).map { line ->
                val parts = line.split('\t')
                Pool(Meal.valueOf(parts[0]), parts[1], parts.drop(2))
            }
            return MenuBook(pools, page.toInt(), Quality.valueOf(quality))
        }
    }
}

internal data class Round(val draw: Draw? = null, val playing: Boolean = false) {
    // Each button and completion callback belongs to exactly one displayed round.
    fun start(
        book: MenuBook,
        from: Long?,
        id: Long,
        choose: (Int) -> Int = Random.Default::nextInt,
    ): Round {
        val pool = book.active
        if (playing || from != draw?.id || pool.dishes.isEmpty()) return this
        val dish = pool.dishes[choose(pool.dishes.size)]
        return Round(Draw(id, pool.meal, dish, book.quality), pool.meal == Meal.BREAKFAST)
    }

    fun finish(id: Long): Round =
        if (playing && draw?.id == id) copy(playing = false) else this

    fun dismiss(id: Long): Round =
        if (!playing && draw?.id == id) Round() else this
}
