package com.suian.shiyungacha

internal const val POOL_NAME_LIMIT = 8

/** 同一页的菜单与搭配一起发布；拖动时只读快照，不按帧访问存储。 */
internal class FamilyLobby private constructor(
    val book: MenuBook,
    private val dining: FamilyDining?,
    private val write: (String) -> Unit,
) {
    val plan = dining?.plan(book)

    enum class Action(val label: String) {
        Add("添加菜品"), Draw("今天吃什么"), Continue("继续选餐")
    }

    val action = when {
        plan?.pending == true -> Action.Continue
        book.active.dishes.isEmpty() -> Action.Add
        else -> Action.Draw
    }

    fun refresh() = if (dining == null) this else FamilyLobby(book, dining, write)

    /** 仅在选池时准备候选，点了添加才保存。追加新页不改变原有待选餐的页号。 */
    fun withBreakfastExample(): MenuBook? {
        val example = dining?.initialBook()?.active ?: return null
        if (book.pools.any { it.meal == example.meal && it.dishes.containsAll(example.dishes) }) return null
        val names = book.pools.mapTo(mutableSetOf()) { it.name }
        val base = "早市二十味"
        var label = base
        var next = 2
        while (label in names) {
            val suffix = (next++).toString()
            label = base.take(POOL_NAME_LIMIT - suffix.length) + suffix
        }
        return book.save(book.pools.size, example.copy(name = label))
    }

    fun save(next: MenuBook): FamilyLobby {
        if (next == book) return this
        if (plan?.pending == true && next.pools[book.page] != book.active) return this
        write(next.encode())
        dining?.changed(book, next)
        return FamilyLobby(next, dining, write)
    }

    fun configure(selected: Int, counts: List<Int>): FamilyLobby {
        if (plan == null || plan.pending || book.active.dishes.isEmpty() || counts.sum() == 0) return this
        dining?.savePlan(book, selected, counts)
        return refresh()
    }

    companion object {
        fun open(raw: String?, dining: FamilyDining?, write: (String) -> Unit): FamilyLobby {
            val book = if (raw == null && dining != null) {
                dining.initialBook().also { write(it.encode()) }
            } else MenuBook.decode(raw)
            return FamilyLobby(book, dining, write)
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
