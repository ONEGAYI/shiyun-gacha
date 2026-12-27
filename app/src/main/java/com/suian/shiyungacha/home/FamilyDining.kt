package com.suian.shiyungacha

/** 模型目录供编辑时选菜；只有保存到奖池的菜才可抽取。 */
internal data class Food(val key: String, val title: String)

/** 独立审片旧方案的搭配与待选数据。家庭包用 TableContract 中的 Combination。 */
internal data class MealPlan(
    val groups: List<String>,
    val presets: List<String>,
    val portions: List<List<Int>>,
    val selected: Int,
    val counts: List<Int>,
    val pending: Boolean,
)
