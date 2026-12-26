package com.suian.shiyungacha

import kotlin.random.Random
import org.junit.Assert.*
import org.junit.Test

class FeastDrawTest {
    @Test fun noMealOrMissingCategoryCannotBeFilledByAnotherCategory() {
        for (allow in listOf(false, true)) {
            assertNull(FeastDraw.deal(emptyList(), allow, Random(0)))
            assertNull(FeastDraw.deal(listOf(listOf("bun", "egg"), emptyList()), allow, Random(0)))
        }
    }

    @Test fun reservesSharedDishForTheOnlySlotThatNeedsIt() {
        val pools = listOf(listOf("tofu", "bun"), listOf("tofu"), listOf("soy"))
        for (seed in 0..31) {
            for (allow in listOf(false, true)) {
                assertEquals(listOf("bun", "tofu", "soy"), FeastDraw.deal(pools, allow, Random(seed)))
            }
        }
    }

    @Test fun enoughDishesInTotalDoesNotResolveALocalShortage() {
        val pools = listOf(listOf("bun", "bun"), listOf("bun"), listOf("soy", "tea"))
        assertNull(FeastDraw.deal(pools, false, Random(1)))
        val wall = requireNotNull(FeastDraw.deal(pools, true, Random(1)))
        assertEquals(listOf("bun", "bun"), wall.take(2))
        assertTrue(wall.last() in pools.last())
    }

    @Test fun allThreeSlotMenusMatchTheMostDiversePossibleMeal() {
        val dishes = listOf("bun", "egg", "tofu")
        val menus = (1..7).map { mask -> dishes.filterIndexed { i, _ -> mask and (1 shl i) != 0 } }
        val random = Random(19)
        for (a in menus) for (b in menus) for (c in menus) {
            val pools = listOf(a, b, c)
            val best = a.maxOf { x -> b.maxOf { y -> c.maxOf { z -> setOf(x, y, z).size } } }
            for (allow in listOf(false, true)) {
                val wall = FeastDraw.deal(pools, allow, random)
                if (!allow && best < 3) {
                    assertNull(pools.toString(), wall)
                } else {
                    requireNotNull(wall) { pools.toString() }
                    assertEquals(3, wall.size)
                    assertTrue(wall.indices.all { wall[it] in pools[it] })
                    assertEquals(pools.toString(), best, wall.toSet().size)
                }
            }
        }
    }

    @Test fun seedReplaysWithoutGivingDuplicateEntriesExtraChances() {
        val menu = listOf("egg", "bun", "tofu", "soy")
        val pools = List(3) { menu }
        val repeated = List(3) { menu + menu }
        val walls = (0..15).map { seed ->
            val wall = FeastDraw.deal(pools, false, Random(seed))
            assertEquals(wall, FeastDraw.deal(repeated, false, Random(seed)))
            wall
        }
        assertTrue(walls.distinct().size > 1)
    }

    @Test fun noTenSlotLimitOrLossOfPortionsWhenRefilling() {
        val dishes = List(20) { "dish-$it" }
        assertEquals(dishes.toSet(), FeastDraw.deal(List(20) { dishes }, false, Random(5))?.toSet())
        val wall = requireNotNull(FeastDraw.deal(List(256) { dishes }, true, Random(5)))
        assertEquals(256, wall.size)
        assertEquals(dishes.toSet(), wall.toSet())
    }

    @Test fun swapStaysLocalAndPrefersUnusedDishesEvenWhenRepeatsAreAllowed() {
        val pools = listOf(listOf("bun"), listOf("bun", "egg", "tofu", "egg"), listOf("soy", "tea"))
        val wall = mutableListOf("bun", "egg", "soy")
        for (seed in 0..15) {
            for (allow in listOf(false, true)) {
                assertEquals("tofu", FeastDraw.swap(pools, wall, 1, allow, Random(seed)))
                assertNull(FeastDraw.swap(pools, wall, 0, allow, Random(seed)))
            }
        }
        assertEquals(listOf("bun", "egg", "soy"), wall)
    }

    @Test fun swapRequiresConsentForASecondServingAndNeverReturnsTheCurrentDish() {
        val pools = List(2) { listOf("bun", "egg", "egg") }
        val wall = listOf("bun", "egg")
        assertNull(FeastDraw.swap(pools, wall, 1, false, Random(1)))
        assertEquals("bun", FeastDraw.swap(pools, wall, 1, true, Random(1)))
        assertNull(FeastDraw.swap(listOf(listOf("egg", "egg")), listOf("egg"), 0, true, Random(1)))
    }
}
