package com.suian.shiyungacha

import java.io.File
import java.io.IOException
import java.time.Instant
import java.time.LocalDateTime
import java.time.ZoneId

/** 同名菜只在身份、分类和快照都相同时合并。更正覆盖显示，不涂掉原始食签。 */
internal data class MealRecord(
    val order: TableOrder?,
    val pool: String,
    val original: List<JournalDish>,
    val correction: List<JournalDish>? = null,
    val draft: List<JournalDish>? = null,
    val removed: Boolean = false,
) {
    constructor(order: TableOrder) : this(order, order.pool,
        order.seats.groupingBy { it }.eachCount().map { (seat, quantity) ->
            JournalDish(seat.category, seat.name, quantity)
        })

    val dishes get() = correction ?: original

    /** 只有原桌还在屏幕上才要展开更正后的份数，原本不相邻的同菜维持原位。 */
    fun display(): List<OrderSeat> {
        val seats = order?.seats ?: return emptyList()
        if (correction == null) return seats
        val lines = seats.distinct().withIndex().associate { it.value to it.index }
        val seen = IntArray(lines.size)
        return buildList {
            for (seat in seats) {
                val i = lines.getValue(seat)
                val line = correction[i]
                val nth = ++seen[i]
                if (nth > line.quantity) continue
                val replacement = if (seat.name == line.name) seat else
                    OrderSeat(seat.groupId, seat.category, "edit-$i", line.name)
                val revised = replacement.copy(category = line.category ?: seat.category)
                add(revised)
                if (nth == original[i].quantity) repeat(line.quantity - nth) { add(revised) }
            }
        }
    }
}

/** 家庭包全进程共用，入口在主线程串行。先持久化完整候选状态，成功后才发布。 */
internal class MealLedger(
    file: File,
    private val now: () -> Long = System::currentTimeMillis,
    private val zone: () -> ZoneId = ZoneId::systemDefault,
) {
    private val store = MealStore(file)
    private var data = store.load()
    private val discarded = mutableMapOf<String, TableOrder>()

    private fun commit(next: MealSnapshot): Boolean {
        try {
            store.save(next)
        } catch (_: IOException) {
            return false
        }
        data = next
        return true
    }

    fun order(menuId: String) = data.pending[menuId]
    fun pending(menuId: String) = order(menuId)?.seats.orEmpty().map { it.name }

    /** 动画和旧 Activity 的迟到回调不能覆盖已经换过或定下的新桌。 */
    fun replace(expected: TableOrder?, next: TableOrder): Boolean {
        if (order(next.menuId) != expected) return false
        if (!commit(data.copy(pending = data.pending + (next.menuId to next)))) return false
        discarded.remove(next.menuId)
        return true
    }

    fun discard(menuId: String): Boolean {
        val old = order(menuId) ?: return false
        if (!commit(data.copy(pending = data.pending - menuId))) return false
        discarded[menuId] = old
        return true
    }

    fun undoDiscard(menuId: String) = discarded[menuId]?.let { replace(null, it) } ?: false

    fun confirm(order: TableOrder): Long? {
        if (data.pending[order.menuId] != order) return null
        var stamp = now()
        while (stamp in data.meals) stamp++
        val next = data.copy(pending = data.pending - order.menuId,
            meals = data.meals + (stamp to MealRecord(order)))
        return stamp.takeIf { commit(next) }
    }

    fun undoConfirm(order: TableOrder, stamp: Long): Boolean {
        if (order.menuId in data.pending || record(stamp)?.order != order) return false
        return commit(data.copy(pending = data.pending + (order.menuId to order), meals = data.meals - stamp))
    }

    fun record(stamp: Long) = data.meals[stamp]?.takeUnless { it.removed }

    fun history(): List<JournalMeal> {
        val local = zone()
        return data.meals.mapNotNull { (stamp, record) ->
            if (record.removed) null else JournalMeal(stamp,
                LocalDateTime.ofInstant(Instant.ofEpochMilli(stamp), local), record.pool, record.dishes)
        }.sortedBy { it.stamp }
    }

    /** 现行菜单可能重新勾回了早先导入的菜。只对照同菜单的快照，返回今天用于抽取的本地编号。 */
    fun recent(menu: MealMenu, rules: TableRules): Set<String> {
        if (!rules.recent) return emptySet()
        val byFood = menu.dishes.associate { it.foodId to it.id }
        val ids = menu.dishes.mapTo(hashSetOf()) { it.id }
        return recent(menu.id, rules) { seat ->
            if (seat.foodId == null) seat.dishId.takeIf { it in ids } else byFood[seat.foodId]
        }
    }

    fun recent(menuId: String, rules: TableRules): Set<String> = recent(menuId, rules) { it.dishId }

    private fun recent(menuId: String, rules: TableRules, resolve: (OrderSeat) -> String?): Set<String> {
        if (!rules.recent || rules.days <= 0) return emptySet()
        val local = zone()
        fun day(stamp: Long) = Instant.ofEpochMilli(stamp).atZone(local).toLocalDate()
        val today = day(now())
        val window = today.minusDays(rules.days.toLong() - 1)..today
        return buildSet {
            for ((stamp, entry) in data.meals) {
                val order = entry.order ?: continue  // 旧版仅存名称，不猜身份。
                if (entry.removed || order.menuId != menuId || day(stamp) !in window) continue
                order.seats.distinct().forEachIndexed { i, seat ->
                    if (seat.name == entry.dishes[i].name) resolve(seat)?.let { add(it) }
                }
            }
        }
    }

    fun draft(stamp: Long) = record(stamp)?.draft

    private fun update(stamp: Long, record: MealRecord) =
        commit(data.copy(meals = data.meals + (stamp to record)))

    fun saveDraft(stamp: Long, dishes: List<JournalDish>): Boolean {
        val original = record(stamp) ?: return false
        if (dishes.size != original.original.size) return false
        return update(stamp, original.copy(draft = dishes.toList()))
    }

    fun cancelDraft(stamp: Long): Boolean {
        val original = record(stamp) ?: return false
        return original.draft == null || update(stamp, original.copy(draft = null))
    }

    fun correct(stamp: Long, dishes: List<JournalDish>): Boolean {
        val saved = record(stamp) ?: return false
        if (saved.original.size != dishes.size) return false
        fun valid(s: String?) = s != null && s.singleLineName() == s && s.hasVisibleName()
        for ((i, dish) in dishes.withIndex()) {
            if (!valid(dish.name) || !valid(dish.category) ||
                dish.quantity !in 1..maxOf(999, saved.original[i].quantity)) return false
        }
        return update(stamp, saved.copy(correction = dishes.toList(), draft = null))
    }

    fun remove(stamp: Long): Boolean {
        val current = record(stamp) ?: return false
        return update(stamp, current.copy(removed = true))
    }

    fun restore(stamp: Long): Boolean {
        val removed = data.meals[stamp]?.takeIf { it.removed } ?: return false
        return update(stamp, removed.copy(removed = false))
    }

    /** 旧池仍按原位置解码。首页存档若稍后才写成功，重试只重新生成搭配，不复活已结束的餐。 */
    fun migrate(old: MenuBook, menus: List<MealMenu>, legacyCount: Int, entries: Map<String, *>): List<MealMenu> {
        val result = menus.mapIndexed { page, menu ->
            val book = old.copy(page = page)
            val plan = entries["plan.$page"] as? String
            FamilyMeals.convertPlan(menu, book, page < legacyCount, plan)
        }
        if (data.migrated) return result
        val pending = menus.mapIndexedNotNull { page, menu ->
            val raw = entries[FamilyMeals.slot(page)] as? String ?: return@mapIndexedNotNull null
            FamilyMeals.convertPending(menu, old.copy(page = page), page < legacyCount, raw)
        }.associateBy { it.menuId }
        val legacy = JournalIndex(entries, true, zone()).allMeals().associate {
            it.stamp to MealRecord(null, requireNotNull(it.pool), it.dishes)
        }
        val next = MealSnapshot(pending + data.pending, legacy + data.meals, migrated = true)
        if (!commit(next)) throw IOException("旧待选餐或食记未能保存")
        return result
    }
}
