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
    val pools: List<Pool> = emptyList(),
    val page: Int = 0,
    val quality: Quality = Quality.AUTO,
    private val legacyScenes: Boolean = false,
) {
    // 真池保留原页号，供搭配和待选餐定位。只在页尾补缺席的场景，不随拖动重建。
    val pages: List<Pool> = buildList {
        addAll(pools)
        for (meal in Meal.entries) {
            if (pools.none { it.meal == meal }) add(Pool(meal, meal.title, emptyList()))
        }
    }
    val active get() = pages[page]
    val preview get() = page !in pools.indices

    fun canChooseScene(index: Int) = index == pools.size ||
        (index in pools.indices && (!legacyScenes || index >= V1_FIXED_SCENE_COUNT))

    fun save(index: Int, pool: Pool): MenuBook {
        val edited = pools.toMutableList()
        if (index == pools.size) edited.add(pool) else edited[index] = pool
        return copy(pools = edited, page = index)
    }

    // 旧菜单保留两列首行；新菜单标记 v2，避免重开时把用户自建的前三池误锁。
    // 每个真实奖池一行，编辑器已过滤名称中的控制字符。
    fun encode() = buildString {
        append("$page\t${quality.name}")
        if (!legacyScenes) append("\t$V2")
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
        private const val V2 = "v2"

        fun decode(raw: String?): MenuBook {
            if (raw == null) return MenuBook()
            val lines = raw.split('\n')
            val header = lines.first().split('\t')
            val (page, quality) = header
            require(header.size == 2 || (header.size == 3 && header[2] == V2))
            val pools = lines.drop(1).map { line ->
                val parts = line.split('\t')
                Pool(Meal.valueOf(parts[0]), parts[1], parts.drop(2))
            }
            return MenuBook(pools, page.toInt(), Quality.valueOf(quality), legacyScenes = header.size == 2)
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
        val pool = book.pools.getOrNull(book.page) ?: return this
        if (playing || from != draw?.id || pool.dishes.isEmpty()) return this
        val dish = pool.dishes[choose(pool.dishes.size)]
        return Round(Draw(id, pool.meal, dish, book.quality), pool.meal == Meal.BREAKFAST)
    }

    fun finish(id: Long): Round =
        if (playing && draw?.id == id) copy(playing = false) else this

    fun dismiss(id: Long): Round =
        if (!playing && draw?.id == id) Round() else this
}
