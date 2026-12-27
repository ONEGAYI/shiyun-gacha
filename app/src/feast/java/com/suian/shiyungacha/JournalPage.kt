package com.suian.shiyungacha

import java.time.LocalDate
import java.time.YearMonth
import kotlin.math.abs

internal data class JournalPage(val month: YearMonth, val day: LocalDate? = null) {
    fun cells(): List<LocalDate?> {
        val offset = month.atDay(1).dayOfWeek.value - 1
        val rows = (offset + month.lengthOfMonth() + 6) / 7
        return List(rows * 7) { i ->
            val number = i - offset + 1
            if (month.isValidDay(number)) month.atDay(number) else null
        }
    }

    fun move(delta: Int) = if (day == null) JournalPage(month.plusMonths(delta.toLong())) else this
    fun open(date: LocalDate) = if (YearMonth.from(date) == month) copy(day = date) else this
    fun select(date: LocalDate, index: JournalIndex) = if (index.day(date).isEmpty()) this else open(date)
    // 从空月的最近一餐进入时，month 仍表示来源，日页只按 day 取数。
    fun recent(date: LocalDate) = copy(day = date)
    fun back(fromWall: Boolean = false) = if (fromWall || day == null) null else copy(day = null)

    companion object {
        fun restore(month: String, day: String?): JournalPage {
            val page = JournalPage(YearMonth.parse(month))
            return if (day == null) page else page.recent(LocalDate.parse(day))
        }
    }
}

internal fun JournalIndex.receiptPage(stamp: Long) = dateOf(stamp)?.let { JournalPage(YearMonth.from(it), it) }

internal fun monthStep(dx: Float, dy: Float, width: Float): Int = when {
    width <= 0f || abs(dx) < width * .16f || abs(dx) < 1.4f * abs(dy) -> 0
    dx < 0f -> 1
    else -> -1
}
