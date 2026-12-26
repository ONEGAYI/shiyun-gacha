package com.suian.shiyungacha

enum class Meal(val title: String) { BREAKFAST("早餐"), LUNCH("午餐"), DINNER("晚餐") }
enum class Quality(val title: String) { AUTO("自动"), SAVER("省电"), BALANCED("均衡"), FINE("精致") }

/** 每次按下 CTA 确定一次；跳过、重组和恢复不重抽。 */
data class Draw(val id: Long, val meal: Meal, val dish: String, val quality: Quality)

/** V12：472 帧表演，最后一拍接 89 帧原音轨尾韵。 */
object Take {
    const val FIRST = 0
    const val LAST = 471
    const val DURATION_MS = 9350L
}
