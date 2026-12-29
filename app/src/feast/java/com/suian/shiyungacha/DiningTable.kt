package com.suian.shiyungacha

import kotlin.random.Random

/** 一次开席的事务入口。原桌是快照，换菜或另抽时才从当前已保存菜单选候选。 */
internal class DiningTable private constructor(
    private val ledger: MealLedger,
    private val menu: MealMenu,
    val rules: TableRules,
    val quality: Quality,
    val library: PackLibrary?,
    var reveal: Boolean,
    private var current: TableOrder,
    private var previous: TableOrder?,
    private val requestAdjustment: (Adjustment) -> Unit,
) {
    companion object {
        fun serve(
            ledger: MealLedger, menu: MealMenu, plan: Combination, rules: TableRules, quality: Quality,
            allowRepeat: Boolean = false, library: PackLibrary? = null, adjust: (Adjustment) -> Unit = {},
        ): DiningTable? {
            val old = ledger.order(menu.id)
            val next = Recipe(menu, plan, rules).draw(allowRepeat, ledger.recent(menu.id, rules)) ?: return null
            if (!ledger.replace(old, next)) return null
            return DiningTable(ledger, menu, rules, quality, library, true, next, old, adjust)
        }

        fun resume(
            ledger: MealLedger, menu: MealMenu, rules: TableRules, quality: Quality,
            library: PackLibrary? = null, adjust: (Adjustment) -> Unit = {},
        ): DiningTable? {
            val order = ledger.order(menu.id) ?: return null
            return DiningTable(ledger, menu, rules, quality, library, false, order, null, adjust)
        }
    }

    val state = FeastSession(FamilyMeals.empty)
    val meal get() = current.meal
    var stamp: Long? = null
        private set
    val canRestore get() = previous != null && stamp == null
    private var recipe = Recipe(menu, current.plan, rules)

    init { present() }

    private fun present() {
        state.present(current.seats, library != null) { index ->
            stamp == null && recipe.alternatives(current, index, true).isNotEmpty()
        }
    }

    fun shortage(index: Int? = null): Shortage? {
        if (index == null) return recipe.shortage(false)
        if (recipe.alternatives(current, index, false).isNotEmpty()) return null
        return if (recipe.alternatives(current, index, true).isNotEmpty())
            Shortage("只剩这餐已有的菜，要再来一份吗？", mayRepeat = true)
        else Shortage("没有可换的菜")
    }

    private fun publish(next: TableOrder, undo: TableOrder?): Boolean {
        if (!ledger.replace(current, next)) return false
        current = next
        previous = undo
        reveal = false
        recipe = Recipe(menu, current.plan, rules)
        present()
        return true
    }

    fun swap(index: Int, allowRepeat: Boolean = false): Boolean {
        if (stamp != null || !state.canSwap(index)) return false
        val next = recipe.swap(current, index, allowRepeat, ledger.recent(menu.id, rules), Random.Default)
            ?: return false
        return publish(next, null)
    }

    fun redraw(allowRepeat: Boolean = false): Boolean {
        if (stamp != null) return false
        val next = recipe.draw(allowRepeat, ledger.recent(menu.id, rules)) ?: return false
        return publish(next, current)
    }

    fun restore(): Boolean {
        if (!canRestore) return false
        return publish(previous ?: return false, null)
    }

    fun adjust() {
        if (stamp == null) requestAdjustment(Adjustment(menu.id, current.plan))
    }

    fun confirm(): Boolean {
        if (stamp != null) return false
        stamp = ledger.confirm(current) ?: return false
        reveal = false
        previous = null
        present()
        return true
    }

    fun undoConfirm(): Boolean {
        if (!ledger.undoConfirm(current, stamp ?: return false)) return false
        stamp = null
        present()
        return true
    }

    /** 历史撤销后不复活待选；更正只改变已定页，撤销定餐仍恢复原始格序。 */
    fun refresh(): Boolean {
        val confirmed = stamp ?: return current == ledger.order(menu.id)
        val record = ledger.record(confirmed) ?: return false
        if (record.order != current) return false
        state.present(record.display(), library != null) { false }
        return true
    }
}
