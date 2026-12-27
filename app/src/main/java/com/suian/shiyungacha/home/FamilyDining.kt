package com.suian.shiyungacha

import android.content.Context


/** 模型目录供编辑时选菜；只有保存到奖池的菜才可抽取。 */
internal data class Food(val key: String, val title: String)

/** 首页只呈现当前奖池的搭配。抽取、换菜、待选状态均由开席流程管理。 */
internal data class MealPlan(
    val groups: List<String>,
    val presets: List<String>,
    val portions: List<List<Int>>,
    val selected: Int,
    val counts: List<Int>,
    val pending: Boolean,
)

internal interface FamilyDining {
    val catalog: List<Food>
    fun plan(book: MenuBook): MealPlan
    fun savePlan(book: MenuBook, selected: Int, counts: List<Int>)
    fun changed(before: MenuBook, after: MenuBook)
    fun enter(context: Context, book: MenuBook, journal: Boolean)
}
