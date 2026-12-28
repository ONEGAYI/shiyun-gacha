package com.suian.shiyungacha

import kotlin.random.Random

/** 一次开席实际可选的菜，以及只由这些菜组成的分类和搭配。 */
internal data class FeastMenu(
    val foods: List<Food>,
    val groups: List<FoodGroup>,
    val presets: List<String>,
    val plans: List<List<Int>>,
    val defaultPlan: Int
)

internal object FamilyMeals {
    val catalog = listOf(
        Food("shaomai","糯米烧卖"),
        Food("huajuan","葱香花卷"),
        Food("har_gow","水晶虾饺"),
        Food("lava_bun","奶黄流沙包"),
        Food("soy_cruller","豆浆油条"),
        Food("scallion_pie","葱油饼"),
        Food("jianbing","煎饼果子"),
        Food("roujiamo","肉夹馍"),
        Food("hot_noodles","热干面"),
        Food("wontons","鲜肉小馄饨"),
        Food("congee","皮蛋瘦肉粥"),
        Food("hulatang","胡辣汤"),
        Food("rice_roll","粢饭团"),
        Food("sandwich","鸡蛋三明治"),
        Food("corn_yam","玉米红薯"),
        Food("yogurt","鲜果燕麦酸奶杯"),
        Food("buns","鲜肉包"),
        Food("custard","水蒸蛋"),
        Food("tea_egg","茶叶蛋"),
        Food("soy_milk","豆浆")
    )
    // 旧 menu.v1 的预置名单及独立审片保持原样，新模型只进入可手选的货架。
    val pickerCatalog = catalog + Food("braise", "红烧肉饭")
    private val groups=listOf(
        FoodGroup("主食",listOf("congee","hulatang","buns","shaomai","huajuan","scallion_pie","jianbing",
            "roujiamo","hot_noodles","wontons","rice_roll","sandwich","soy_cruller")),
        FoodGroup("点心",listOf("tea_egg","custard","har_gow","lava_bun","corn_yam","shaomai","huajuan")),
        FoodGroup("饮品",listOf("soy_milk","yogurt","soy_cruller"))
    )
    private val presets=listOf("赶车","日常","周末")
    private val models = catalog.associateBy { it.title }

    // 独立审片保持 V19.2 的固定候选顺序和搭配，不经过家庭奖池。
    val screening get() = FeastMenu(catalog, groups, presets,
        listOf(listOf(1, 0, 0), listOf(1, 1, 1), listOf(2, 1, 1)), 1)
    val empty = FeastMenu(emptyList(), emptyList(), listOf(""), listOf(emptyList()), 0)

    // menu.v1 的奖池只追加或原位编辑，不用可改名的池名、场景或当前菜名作索引。
    fun slot(page: Int) = "pending.$page"
    fun session(book: MenuBook, legacy: Boolean) = FeastSession(menu = menu(book.active, legacy))

    private fun menu(pool: Pool, legacy: Boolean): FeastMenu {
        val foods = pool.dishes.distinct().map { name ->
            models[name] ?: Food(DishCard.key(name), name)
        }
        val keys = foods.map { it.key }
        if (legacy || pool.meal != Meal.BREAKFAST || foods.isEmpty()) {
            val label = when {
                legacy -> "未分类"
                pool.meal == Meal.LUNCH -> "午餐"
                pool.meal == Meal.DINNER -> "晚餐"
                else -> "未分类"
            }
            val portions = if (keys.isEmpty()) listOf(0) else (1..minOf(3, keys.size)).toList()
            return FeastMenu(foods, listOf(FoodGroup(label, keys)),
                listOf("单份", "双拼", "三味").take(portions.size), portions.map { listOf(it) }, 0)
        }
        val active = groups.map { group -> group.copy(dishes = group.dishes.filter { it in keys }) }
            .filter { it.dishes.isNotEmpty() }.toMutableList()
        val assigned = active.flatMap(FoodGroup::dishes).toSet()
        val extra = keys.filterNot { it in assigned }
        if (extra.isNotEmpty()) active.add(FoodGroup("未分类", extra))
        // 用开席时相同的增广匹配判断份数；不提前占掉烧卖这类跨组的唯一候选。
        // 只判断是否有解，独立随机源不消耗正式抽取序列。
        val slots = mutableListOf<List<String>>()
        fun fits(group: FoodGroup) =
            FeastDraw.deal(slots + listOf(group.dishes), false, Random(0)) != null
        val daily = active.map { group ->
            if (fits(group)) { slots.add(group.dishes); 1 } else 0
        }
        val single = active.indices.map { if (it == 0) 1 else 0 }
        val weekend = daily.toMutableList()
        val more = active.indexOfFirst(::fits)
        if (more >= 0) weekend[more]++
        return FeastMenu(foods, active, presets, listOf(single, daily, weekend), 1)
    }

    /** 把开席时的餐单和已经抽好的格子一起保存。后来编辑的菜单只影响新的一餐。 */
    fun pending(pool: Pool, state: FeastSession): String =
        state.pack() + "\n" + MenuBook(listOf(pool)).encode()

    fun resume(book: MenuBook, legacy: Boolean, plan: String?, pending: String?): Pair<Pool, FeastSession> {
        // 预览页只有场景，没有可以归属待选餐的奖池。
        if (!book.preview && pending != null && '\n' in pending) {
            // 只有单池、首页和有效格子构成完整快照。损坏的待选餐不影响原奖池。
            val snapshot = runCatching { MenuBook.decode(pending.substringAfter('\n')) }.getOrNull()
            if (snapshot != null && snapshot.page == 0 && snapshot.pools.size == 1) {
                val saved = session(snapshot, legacy)
                saved.restore(pending.substringBefore('\n'))
                if (saved.wall.isNotEmpty()) return snapshot.active to saved
            }
        }
        val current = session(book, legacy)
        current.restore(plan)
        return book.active to current
    }

    /** 0.6 的列号仅在原始奖池上有意义。未显式保存的「日常」绝不能成为默认搭配。 */
    fun convertPlan(menu: MealMenu, book: MenuBook, legacy: Boolean, encoded: String?): MealMenu {
        if (encoded == null || menu.dishes.isEmpty()) return menu
        val old = session(book, legacy)
        if (!old.restore(encoded) || old.wall.isNotEmpty()) return menu
        val count = old.counts.sumOf { it.toLong() }
        if (count !in 1..Int.MAX_VALUE.toLong()) return menu
        val name = old.presets[old.selected]
        return menu.copy(presets = listOf(Combination(name, mapOf("未分类" to count.toInt()))), selected = name)
    }

    fun convertPending(menu: MealMenu, book: MenuBook, legacy: Boolean, encoded: String): TableOrder? {
        val (pool, saved) = resume(book, legacy, null, encoded)
        if (saved.wall.isEmpty()) return null
        val seats = saved.wall.mapIndexed { i, key ->
            val label = saved.groups[saved.groupAt(i)].label
            val group = if (pool.meal == Meal.BREAKFAST) label else "未分类"
            val title = saved.byId.getValue(key).title
            val model = models[title]?.key
            // 只有旧格式才用菜名定位原池行号。已移除的手写菜不能冒用后来补进同一行的单品。
            val row = book.active.dishes.indexOf(title)
            val id = model ?: if (row >= 0) "old-${book.page}-$row" else "archived-${book.page}-$key"
            OrderSeat(group, label, id, title, model)
        }
        return TableOrder(menu.id, pool.name, pool.meal, saved.presets[saved.selected], seats)
    }
}
