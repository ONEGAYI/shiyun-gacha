package com.suian.shiyungacha

internal const val POOL_NAME_LIMIT = 8

/** 同一页的菜单与搭配一起发布；拖动时只读快照，不按帧访问存储。 */
internal class FamilyLobby private constructor(
    val book: MenuBook,
    private val dining: FamilyDining?,
    private val unreviewed: Set<Int>,
    private val write: (String, Set<Int>) -> Unit,
) {
    val family = dining != null
    val catalog get() = dining?.catalog.orEmpty()
    val plan = if (book.preview) null else dining?.plan(book)

    enum class Action(val label: String) {
        Create("新建奖池"), Review("确认奖池"), Add("添加菜品"), Draw("今天吃什么"), Continue("继续选餐")
    }

    val action = when {
        book.preview -> Action.Create
        plan?.pending == true -> Action.Continue
        book.page in unreviewed -> Action.Review
        book.active.dishes.isEmpty() -> Action.Add
        else -> Action.Draw
    }

    fun refresh() = if (!family) this else FamilyLobby(book, dining, unreviewed, write)

    /** 换页、改画质不代表同意旧例菜；只有从编辑器保存才解除该池的确认要求。 */
    fun save(next: MenuBook, fromEditor: Boolean = false): FamilyLobby {
        if (plan?.pending == true && next.pools.getOrNull(book.page) != book.active) return this
        val remaining = if (fromEditor) unreviewed - next.page else unreviewed
        if (next == book && remaining == unreviewed) return this
        write(next.encode(), remaining)
        if (next != book) dining?.changed(book, next)
        return FamilyLobby(next, dining, remaining, write)
    }

    fun configure(selected: Int, counts: List<Int>): FamilyLobby {
        if (plan == null || action != Action.Draw || counts.sum() == 0) return this
        dining?.savePlan(book, selected, counts)
        return refresh()
    }

    companion object {
        fun open(
            raw: String?, dining: FamilyDining?, unreviewed: Set<Int>? = null,
            write: (String, Set<Int>) -> Unit,
        ): FamilyLobby {
            val book = MenuBook.decode(raw)
            return FamilyLobby(book, dining, unreviewed ?: originalExamples(book, dining), write)
        }

        // 旧版自动写入和用户手填没有来源标记。只提示原位、原名、原顺序完全吻合的出厂行；
        // 不删内容，不改变已有页号与待选快照。新建的同名同菜奖池不进入这条升级路径。
        private fun originalExamples(book: MenuBook, dining: FamilyDining?): Set<Int> {
            val modeled = dining?.catalog?.map { it.title }.orEmpty()
            return book.pools.indices.filterTo(mutableSetOf()) { i ->
                val pool = book.pools[i]
                !book.canChooseScene(i) && pool.name == pool.meal.title && when (i) {
                    0 -> pool.meal == Meal.BREAKFAST && (pool.dishes == listOf("茶叶蛋") ||
                        modeled.size == 20 && pool.dishes == modeled)
                    1 -> pool == Pool(Meal.LUNCH, "午餐", listOf("番茄鸡蛋面", "红烧牛肉饭", "三鲜饺子"))
                    2 -> pool == Pool(Meal.DINNER, "晚餐", listOf("清蒸鲈鱼", "宫保鸡丁", "砂锅豆腐"))
                    else -> false
                }
            }
        }
    }
}

internal val MealPlan.choice: String
    get() = if (counts == portions[selected]) presets[selected] else "自选"

internal val MealPlan.drawCount: String
    get() = when (val size = counts.sum()) {
        0 -> "未选"
        1 -> "单抽"
        else -> "${size}连抽"
    }
