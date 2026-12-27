package com.suian.shiyungacha

import android.app.Application
import android.content.Context
import android.content.Intent

/** 只在家庭包的 Manifest 注册。主场和餐桌在同一个进程、同一个私有存储内。 */
internal class FamilyApplication : Application(), FamilyDining {
    val quality = MealQuality()
    private val kitchen by lazy { getSharedPreferences("kitchen", MODE_PRIVATE) }
    private val orders by lazy { getSharedPreferences("feast19", MODE_PRIVATE) }

    override fun onCreate() {
        super.onCreate()
        if (!kitchen.contains("family.legacyCount")) {
            val old = kitchen.getString("menu.v1", null)
            val count = if (old == null) 0 else MenuBook.decode(old).pools.size
            kitchen.edit().putInt("family.legacyCount", count).apply()
        }
    }

    override val catalog get() = FamilyMeals.catalog
    private fun legacy(page: Int) = page < kitchen.getInt("family.legacyCount", 0)
    private fun planKey(page: Int) = "plan.$page"

    fun order(book: MenuBook) = FamilyMeals.resume(book, legacy(book.page),
        orders.getString(planKey(book.page), null), orders.getString(FamilyMeals.slot(book.page), null))

    fun book(page: Int): MenuBook {
        val saved = MenuBook.decode(kitchen.getString("menu.v1", null))
        return if (page in saved.pages.indices) saved.copy(page = page) else saved
    }

    override fun plan(book: MenuBook) = order(book).second.plan()

    override fun savePlan(book: MenuBook, selected: Int, counts: List<Int>) {
        if (book.active.dishes.isEmpty()) return
        val state = order(book).second
        if (state.wall.isNotEmpty()) return
        state.configure(selected, counts)
        orders.edit().remove(FamilyMeals.slot(book.page))
            .putString(planKey(book.page), state.pack()).apply()
    }

    override fun changed(before: MenuBook, after: MenuBook) {
        val previous = before.pools.getOrNull(after.page) ?: return
        if (previous.dishes == after.active.dishes && previous.meal == after.active.meal) return
        // 分类有变化时不能按旧列号套份数；换页、改池名、调画质不重置搭配。
        val old = FamilyMeals.session(before.copy(page = after.page), legacy(after.page))
        val next = FamilyMeals.session(after, legacy(after.page))
        if (old.items.isEmpty() || next.items.isEmpty() ||
            old.plan().groups != next.plan().groups || old.presets != next.presets)
            orders.edit().remove(planKey(after.page)).apply()
    }

    override fun enter(context: Context, book: MenuBook, journal: Boolean) {
        context.startActivity(Intent(context, FeastActivity::class.java)
            .putExtra(PAGE, book.page).putExtra(JOURNAL, journal)
            .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP))
    }

    companion object {
        const val PAGE = "pool.page"
        const val JOURNAL = "open.journal"
    }
}
