package com.suian.shiyungacha

import android.content.Context
import androidx.compose.runtime.*

internal class HomeNotice(val label: String, val undo: (() -> Unit)? = null)
internal enum class ExtraSheet { Settings, Archive, Prices }

/** 只暂存这次点击，不预抽、不改待选。返回或旧协程晚到时不能再打开一桌。 */
internal class MealEntrance(private val packs: PackStore?) {
    var waiting by mutableStateOf<(() -> Unit)?>(null)
        private set

    fun start(action: () -> Unit) {
        if (waiting != null) return
        if (packs == null || packs.readyForMeal) action()
        else waiting = action
    }

    fun cancel(action: () -> Unit) {
        if (waiting === action) waiting = null
    }

    suspend fun continueWhenReady(action: () -> Unit) {
        packs?.snapshot()
        if (waiting !== action) return
        waiting = null
        action()
    }
}

/** 入口只负责导航与落盘顺序。抽取、待选快照和食记事务由同一个 DiningRoom 完成。 */
internal class HomeControl(
    private val context: Context,
    private val store: HomeStore,
    val room: DiningRoom?,
    initial: FamilyLobby,
    private val localDraw: (MealMenu, Quality) -> Unit,
) {
    var path by mutableStateOf(MealPath(initial))
        private set
    val book get() = path.lobby
    var sheet by mutableStateOf<ExtraSheet?>(null)
    var notice by mutableStateOf<HomeNotice?>(null)
    val entrance = MealEntrance(room?.packs)
    private var entered by mutableStateOf(false)
    val busy get() = entered || entrance.waiting != null
    var revision by mutableIntStateOf(0)
        private set

    private fun error(label: String): Boolean {
        notice = HomeNotice(label)
        return false
    }

    private fun set(next: MealPath, durable: Boolean = false): Boolean {
        if (next.lobby != book && !store.write(next.lobby, durable))
            return error("没能保存，原内容还在，请重试")
        path = next
        notice = null
        return true
    }

    fun settings(next: FamilyLobby) { set(path.copy(lobby = next)) }
    fun scene(meal: Meal) { if (!busy) settings(book.copy(meal = meal)) }
    fun preset(name: String?) { settings(book.pickPreset(name)) }
    fun show(extra: ExtraSheet?) { sheet = extra; notice = null }

    fun followPacks(library: PackLibrary) {
        val next = book.registerDefinitions(library).followPacks(library)
        val updated = path.withBook(next)
        if (updated != path) set(updated, durable = true)
    }

    /** 标签管理和菜品更新作为一笔本地写入。即使当前菜单还没有落入 drafts 也保留编辑页。 */
    fun commitBook(next: FamilyLobby): Boolean {
        if (busy) return false
        var synced = next
        for (menu in next.menus) {
            val old = book.menus.find { it.id == menu.id }
            if (menu.categories != old?.categories) synced = synced.includeTags(menu)
        }
        return set(path.withBook(synced), durable = true)
    }

    fun returned() {
        entered = false
        revision++
        val adjustment = room?.takeAdjustment() ?: return
        if (book.menus.any { it.id == adjustment.menuId }) {
            val saved = book.choose(adjustment.menuId)
            if (saved.active?.id == adjustment.menuId) {
                set(MealPath(saved).measure(adjustment.plan))
            } else edit(adjustment.menuId)
        }
    }

    fun edit(id: String? = null, create: Boolean = false) {
        if (busy) return
        show(null)
        set(path.edit(id, create))
    }

    fun change(next: EditBasket) {
        if (busy || next.menu.id != path.basket?.menu?.id) return
        val sameOptions = next.menu == path.basket?.menu && next.plan == path.basket?.plan
        set(path.change(if (sameOptions) next else next.copy(allowRepeat = false)))
    }

    fun back(discard: Boolean = false) {
        if (path.basket == null || busy) return
        set(if (discard) path.cancel() else path.back(), durable = discard)
    }

    fun importMenu(menu: MealMenu): Boolean {
        if (busy) return false
        val next = path.importCopy(menu) ?: return false
        if (!set(next, durable = true)) return false
        sheet = null
        notice = HomeNotice("已导入${menu.meal.title}菜单 · ${menu.dishes.size} 道")
        return true
    }

    fun deleteMenu() {
        val before = book
        val target = path.basket?.menu ?: return
        if (busy || path.supplying || !set(MealPath(before.delete(target.id)), true)) return
        notice = HomeNotice("已移走「" + target.name + "」") {
            if (set(MealPath(before), true)) revision++
        }
    }

    fun measure() {
        if (busy || path.menu == null) return
        if (path.supplying) {
            // 在加菜页点份数，回原来的面板；没有保存的选菜仍是草稿。
            back()
        } else set(path.measure())
    }

    fun closePanel() {
        val wall = path.panel?.fromWall == true
        if (busy || path.panel == null || !set(path.closePanel())) return
        if (wall) resume()
    }

    fun tune(amount: PortionEdit) { set(path.tune(amount)) }
    fun supply() { set(path.supply()) }
    fun supplyPrices() {
        if (!busy && path.panel != null && set(path.supply())) show(ExtraSheet.Prices)
    }
    fun keepPreset() { set(path.keepPreset(), true) }
    fun removePreset(name: String) { set(path.removePreset(name), true) }

    fun shortage(menu: MealMenu, plan: Combination, allow: Boolean): Shortage? =
        room?.shortage(menu, plan, book.rules, allow && book.rules.repeat == RepeatRule.ASK)

    fun usePortions() {
        val value = path.panel?.amount ?: return
        val target = path.menu ?: return
        if (busy || value.amount < 1 || path.lostGroups.isNotEmpty()) return
        if (path.basket != null) {
            set(path.toEditor())
        } else launch(target, value.combination, value.allowRepeat) { opened ->
            if (opened) set(path.closePanel())
        }
    }

    fun save(draw: Boolean) {
        val edit = path.basket ?: return
        if (busy) return
        if (draw && (edit.menu.dishes.isEmpty() || shortage(edit.menu, edit.plan, edit.allowRepeat) != null)) {
            measure()
            return
        }
        val before = path
        if (!set(path.save(), true)) return
        if (draw) launch(edit.menu, edit.plan, edit.allowRepeat) { opened ->
            // 菜单已写入；停在这张菜单而不是退回旧首页，让用户可以直接重试。
            if (!opened) path = path.copy(basket = before.basket)
        }
    }

    fun start() {
        if (busy) return
        val current = book.active
        when {
            current == null || current.dishes.isEmpty() -> edit()
            shortage(current, current.defaultCombination, false) != null -> measure()
            else -> launch(current, current.defaultCombination, false)
        }
    }

    private fun launch(menu: MealMenu, plan: Combination, allow: Boolean, done: (Boolean) -> Unit = {}) {
        if (busy) return
        if (room == null) {
            localDraw(menu, book.quality)
            done(true)
            return
        }
        entrance.start {
            entered = room.serve(context, menu, plan, book.rules, book.quality, allow && book.rules.repeat == RepeatRule.ASK)
            if (!entered) error("没能保存新桌，上一桌未变，请重试")
            done(entered)
        }
    }

    fun resume(menu: MealMenu? = book.active) {
        if (room == null || busy || menu == null) return
        val usable = if (menu.id in book.archive) menu.copy(dishes = emptyList()) else menu
        entrance.start {
            entered = room.resume(context, usable, book.rules, book.quality)
            if (!entered) { revision++; error("暂时打不开这餐，请重试") }
        }
    }

    fun discard(id: String) {
        if (busy || room == null) return
        if (!room.discard(id)) { error("没有放弃成功，请重试"); return }
        revision++
        notice = HomeNotice("已放弃这餐") {
            if (room.undoDiscard(id)) { revision++; notice = null }
            else error("没能恢复这餐，请重试")
        }
    }

    fun journal() {
        if (busy || room == null) return
        entered = true
        room.journal(context)
    }
}
