package com.suian.shiyungacha

import java.time.LocalDate
import java.time.YearMonth
import org.junit.Assert.*
import org.junit.Test

class JournalPageTest {
    private val today = LocalDate.of(2026, 12, 27)

    @Test fun blankDatesStayOnTheCalendarWhileADayWithAReceiptOpens() {
        val stamp = java.time.Instant.parse("2026-12-26T16:05:00Z").toEpochMilli()
        val index = JournalIndex(mapOf("meal:$stamp" to "\n晨市\n主食 · 烧卖"), true,
            java.time.ZoneId.of("Asia/Shanghai"))
        val calendar = JournalPage(YearMonth.from(today))
        assertEquals(calendar, calendar.select(today.minusDays(1), index))
        assertEquals(today, calendar.select(today, index).day)
    }

    @Test fun aMonthStartsOnMondayAndKeepsAllWeeksIncludingLeapDay() {
        for (year in 2024..2031) for (n in 1..12) {
            val month = YearMonth.of(year, n)
            val cells = JournalPage(month).cells()
            assertEquals(0, cells.size % 7)
            assertEquals((1..month.lengthOfMonth()).map { month.atDay(it) }, cells.filterNotNull())
            cells.forEachIndexed { index, day ->
                if (day != null) assertEquals(index % 7 + 1, day.dayOfWeek.value)
            }
        }
        assertEquals(42, JournalPage(YearMonth.of(2026, 8)).cells().size)
        assertEquals(28, JournalPage(YearMonth.of(2027, 2)).cells().size)
    }

    @Test fun openFromSummaryAndReturnToTheSameMonthWithoutTouchingToday() {
        val start = JournalPage(YearMonth.from(today))
        val next = start.move(1)
        assertEquals(YearMonth.of(2027, 1), next.month)
        assertEquals(start, next.move(-1))
        val detail = next.open(LocalDate.of(2027, 1, 3))
        assertEquals(next, detail.back())
        assertNull(next.back())
        assertEquals(next, next.open(today))
        assertEquals(detail, detail.move(1))
        assertEquals(detail, JournalPage.restore(detail.month.toString(), detail.day.toString()))
        assertEquals(next, JournalPage.restore(next.month.toString(), null))
    }

    @Test fun openingTheLastMealFromAnEmptyMonthPreservesTheSourceMonth() {
        val january = JournalPage(YearMonth.of(2027, 1))
        val jump = january.recent(today)
        assertEquals(today, jump.day)
        assertEquals(january, jump.back())
        assertEquals(jump, JournalPage.restore(jump.month.toString(), today.toString()))
    }

    @Test fun onlyAnIntentionalSidewaysSwipeChangesMonth() {
        assertEquals(1, monthStep(-95f, 38f, 360f))
        assertEquals(-1, monthStep(130f, 2f, 360f))
        assertEquals(0, monthStep(-11f, 2f, 360f))
        assertEquals(0, monthStep(65f, 94f, 360f))
    }
}
