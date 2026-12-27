package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.LocalTime
import java.time.YearMonth
import java.time.ZoneId
import java.time.ZoneOffset

class JournalIndexTest {
    private val shanghai = ZoneId.of("Asia/Shanghai")

    @Test fun receiptLinkOpensItsOwnDayAndKeepsDistinctDishesWithTheSameCaption() {
        val first = JournalMeal(1L, LocalDateTime.parse("2026-12-26T23:58:00"), "晚饭", listOf(
            JournalDish("汤羹", "番茄汤", 2), JournalDish("汤羹", "番茄汤", 1)))
        val second = first.copy(stamp = 2L, time = first.time.plusMinutes(5))
        val index = JournalIndex(listOf(second, first))
        assertEquals(listOf(first, second), index.allMeals())
        val detail = index.receiptPage(1L)!!
        assertEquals(LocalDate.of(2026, 12, 26), detail.day)
        assertEquals(listOf(first), index.day(detail.day!!))
        assertNull(index.receiptPage(3L))
        assertNull(detail.back(fromWall = true))
        assertEquals(JournalPage(YearMonth.of(2026, 12)), detail.back())
    }

    @Test fun correctingOneRowKeepsItsNeighboursAndDoesNotMutateTheOriginal() {
        val dish = JournalDish("饮品", "豆浆", 1)
        val meal = JournalMeal(19L, LocalDateTime.parse("2026-12-27T08:01:00"), "早餐", listOf(dish, dish))
        val blank = JournalCorrection(meal).replace(1, dish.copy(name = "\u200b"))
        assertFalse(blank.valid)
        val draft = JournalCorrection(meal, blank.rows)
        val corrected = draft.replace(1, JournalDish("热饮", "牛奶\n · ☕️", 2))
        assertTrue(corrected.valid)
        assertEquals(listOf(dish, JournalDish("热饮", "牛奶 · ☕️", 2)), corrected.rows)
        assertEquals(listOf(dish, dish), meal.dishes)
        assertFalse(draft.replace(1, dish.copy(category = " ")).valid)
        assertFalse(draft.replace(1, dish.copy(quantity = 0)).valid)
        assertFalse(draft.replace(1, dish.copy(quantity = 1000)).valid)
        assertTrue(JournalCorrection(meal.copy(dishes = listOf(dish.copy(quantity = 1024)))).valid)
    }

    @Test fun familySnapshotKeepsPunctuationAndCountsPortionsWithinEachCategory() {
        val stamp = Instant.parse("2024-02-29T00:45:03.123Z").toEpochMilli()
        val snapshot = "\n早市 · 老街、北门\n主食 · 菜、肉 · 双拼\n主食 · 烧卖\n主食 · 菜、肉 · 双拼\n点心 · 烧卖"
        val index = JournalIndex(mapOf("meal:$stamp" to snapshot), integrated = true, zone = shanghai)

        val expected = JournalMeal(stamp, LocalDateTime.parse("2024-02-29T08:45:03.123"), "早市 · 老街、北门", listOf(
            JournalDish("主食", "菜、肉 · 双拼", 2),
            JournalDish("主食", "烧卖", 1),
            JournalDish("点心", "烧卖", 1)
        ))
        assertEquals(listOf(expected), index.day(LocalDate.of(2024, 2, 29)))
    }

    @Test fun screeningReadsBothGenerationsWithoutTakingTheFirstDishAsAPool() {
        val old = Instant.parse("2026-01-01T00:00:00Z").toEpochMilli()
        val current = Instant.parse("2026-01-02T00:00:00Z").toEpochMilli()
        val index = JournalIndex(mapOf(
            "meal:$old" to "主食 · 糯米烧卖、点心 · 水蒸蛋、点心 · 水蒸蛋",
            "meal:$current" to "\n主食 · 菜、肉 · 双拼\n饮品 · 豆浆"
        ), integrated = false, zone = shanghai)

        val first = index.day(LocalDate.of(2026, 1, 1)).single()
        val second = index.day(LocalDate.of(2026, 1, 2)).single()
        assertNull(first.pool)
        assertNull(second.pool)
        assertEquals(listOf(JournalDish("主食", "糯米烧卖", 1), JournalDish("点心", "水蒸蛋", 2)), first.dishes)
        assertEquals(listOf(JournalDish("主食", "菜、肉 · 双拼", 1), JournalDish("饮品", "豆浆", 1)), second.dishes)
    }

    @Test fun repeatedClockHourStillOrdersDistinctMealsByConfirmationInstant() {
        val earlier = Instant.parse("2026-11-01T05:55:00Z").toEpochMilli()
        val later = Instant.parse("2026-11-01T06:05:00Z").toEpochMilli()
        val sameMeal = "\n夜市\n点心 · 芝麻糊"
        val index = JournalIndex(mapOf("meal:$later" to sameMeal, "meal:$earlier" to sameMeal),
            integrated = true, zone = ZoneId.of("America/New_York"))

        val meals = index.day(LocalDate.of(2026, 11, 1))
        assertEquals(listOf(earlier, later), meals.map { it.stamp })
        assertEquals(listOf(LocalTime.of(1, 55), LocalTime.of(1, 5)), meals.map { it.time.toLocalTime() })
        assertEquals(listOf(1, 1), meals.map { it.dishes.single().quantity })
    }

    @Test fun monthUsesLocalMidnightAndListsOnlyDaysWithMealsNewestFirst() {
        val previous = Instant.parse("2025-12-31T15:59:59.999Z").toEpochMilli()
        val midnight = previous + 1
        val last = Instant.parse("2026-01-31T15:59:59.999Z").toEpochMilli()
        val entries = listOf(last, midnight + 1, previous, midnight).associate { "meal:$it" to "\n小馆\n午餐 · 牛肉面" }
        val january = YearMonth.of(2026, 1)
        val firstDay = january.atDay(1)
        val lastDay = january.atEndOfMonth()
        val december31 = LocalDate.of(2025, 12, 31)

        val local = JournalIndex(entries, integrated = true, zone = shanghai)
        assertEquals(lastDay, local.latest)
        assertEquals(listOf(lastDay, firstDay), local.month(january).keys.toList())
        assertEquals(listOf(midnight, midnight + 1), local.month(january).getValue(firstDay).map { it.stamp })
        assertEquals(previous, local.day(december31).single().stamp)
        assertTrue(local.day(january.atDay(2)).isEmpty())
        assertTrue(local.month(january.plusMonths(1)).isEmpty())

        val utc = JournalIndex(entries, integrated = true, zone = ZoneOffset.UTC)
        assertEquals(listOf(lastDay), utc.month(january).keys.toList())
        assertEquals(listOf(previous, midnight, midnight + 1), utc.day(december31).map { it.stamp })
    }

    @Test fun pendingPlansForeignKeysAndInvalidValuesDoNotCreateOrChangeMeals() {
        val snapshot = "\n早餐\n主食 · 热干面"
        val entries = mutableMapOf<String, Any?>(
            "pending" to snapshot, "pending.1" to snapshot, "plan.1" to snapshot,
            "123" to snapshot, "xmeal:123" to snapshot, "meal:" to snapshot,
            "meal:123:4" to snapshot, "meal:xyz" to snapshot, "meal:9223372036854775808" to snapshot,
            "meal:-1" to snapshot, "meal:+1" to snapshot, "meal:01" to snapshot,
            "meal:2" to 42, "meal:3" to setOf(snapshot), "meal:4" to null
        )
        assertNull(JournalIndex(entries, integrated = true, zone = shanghai).latest)

        entries["meal:1"] = snapshot
        val original = entries.toMap()
        val index = JournalIndex(entries, integrated = true, zone = shanghai)
        assertEquals(original, entries)
        entries.clear()
        assertEquals(listOf(1L), index.day(LocalDate.of(1970, 1, 1)).map { it.stamp })
    }

    @Test fun damagedSnapshotsNeverInventDishesOrShowOnlyHalfOfAConfirmedMeal() {
        val broken = listOf(
            "", "乱码", "\n", "\n早市 · 北门", "\n  \n饮品 · 豆浆", "早餐\n饮品 · 豆浆",
            "\n早餐\n豆浆", "\n早餐\n · 豆浆", "\n早餐\n饮品 ·   ", "\n早餐\n饮品 · 豆浆\n点心 ·",
            "\n早餐\n饮品 · 豆\uFFFD", "\n早餐\n饮品 · 豆\uD83C", "\n早\u0000餐\n饮品 · 豆浆"
        )
        val entries = broken.mapIndexed { i, value -> "meal:${i + 2}" to value }.toMap() +
            ("meal:1" to "\n早餐\n主食 · 👨‍🍳特制饭团🍙")
        val index = JournalIndex(entries, integrated = true, zone = shanghai)
        val meal = index.day(LocalDate.of(1970, 1, 1)).single()
        assertEquals(listOf(JournalDish("主食", "👨‍🍳特制饭团🍙", 1)), meal.dishes)

        val screening = JournalIndex(mapOf(
            "meal:1" to "乱码", "meal:2" to "饮品 · 豆浆、", "meal:3" to "\n主食 · 油条\n点心 · "
        ), integrated = false, zone = shanghai)
        assertNull(screening.latest)
    }

    @Test fun invisibleFieldsDoNotCountAsMealsButEmojiNamesKeepTheirJoiners() {
        for (invisible in listOf("\u200B", "\u200D", "\uFE0F", "\u00AD", " \u200D\u2060\uFE0F ")) {
            val snapshots = mapOf(
                "meal:1" to "\n早餐\n主食 · $invisible",
                "meal:2" to "\n早餐\n$invisible · 烧卖",
                "meal:3" to "\n$invisible\n主食 · 烧卖"
            )
            assertNull(JournalIndex(snapshots, integrated = true, zone = ZoneOffset.UTC).latest)
        }
        val valid = mapOf("meal:1" to "\n👩‍🍳\n饮品 · ☕️")
        val index = JournalIndex(valid, integrated = true, zone = ZoneOffset.UTC)
        val meal = index.day(LocalDate.of(1970, 1, 1)).single()
        assertEquals("👩‍🍳", meal.pool)
        assertEquals(listOf(JournalDish("饮品", "☕️", 1)), meal.dishes)
    }
}
