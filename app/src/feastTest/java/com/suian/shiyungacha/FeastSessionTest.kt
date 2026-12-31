package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class FeastSessionTest {
    private fun screening(seed: Int) = FeastSession(FamilyMeals.screening, Random(seed))

    @Test fun identicalArtworkStillAnnouncesEachSeatsOwnVariantAndPrice() {
        val state = FeastSession(FamilyMeals.empty)
        val cold = OrderSeat("drink", "饮品", "soy", "豆浆", variantId = "a",
            variantLabel = "冰、无糖", priceFen = 325)
        val hot = cold.copy(variantId = "b", variantLabel = "热、无糖", priceFen = 0)
        state.present(listOf(cold, hot)) { false }
        assertEquals(state.wall.first(), state.wall.last())
        assertEquals("已定，第1份，饮品，豆浆，冰、无糖，¥3.25", state.receiptDescription(0))
        assertEquals("已定，第2份，饮品，豆浆，热、无糖，免费", state.receiptDescription(1))
    }

    @Test fun theOriginalRecordingCanBeComparedWithoutReplacingItsDraws() {
        val f=java.io.File.createTempFile("service","shot")
        try {
            f.writeText("46488946")
            val meal=FeastSession.forScreening(f)
            assertFalse(f.exists())
            assertEquals(FamilyMeals.catalog, FeastSession.forScreening(f).items)
            meal.select(1)
            meal.adjust(0,1)
            assertTrue(meal.open(false))
            assertEquals(listOf("buns","wontons","tea_egg","yogurt"),meal.wall)
            assertTrue(meal.swap(0,false))
            assertEquals(listOf("shaomai","wontons","tea_egg","yogurt"),meal.wall)
            assertTrue(meal.open(false))
            assertEquals(listOf("sandwich","congee","lava_bun","yogurt"),meal.wall)
        } finally {
            f.delete()
        }
    }

    @Test fun onePlacePerPortionAndAllTwentyAppearInMenus() {
        val state=screening(8)
        assertEquals(FamilyMeals.catalog, state.items)
        assertEquals(20, state.items.map { it.key }.distinct().size)
        assertEquals(20, state.items.map { it.title }.distinct().size)
        assertEquals(state.items.map { it.key }.toSet(),state.groups.flatMap { it.dishes }.toSet())
        state.select(0)
        assertEquals(1,state.size)
        state.select(1)
        assertEquals(3,state.size)
        state.select(2)
        assertTrue(state.size>3)
        state.adjust(0,1)
        val modified=state.size
        state.select(1);state.select(2)
        assertEquals(modified-1,state.size)
    }

    @Test fun openingAlreadyCommitsTheWholeWallNeverTheJournal() {
        val s=screening(42)
        s.select(1)
        assertTrue(s.open(false))
        val first=s.wall.toList()
        assertEquals(3,first.distinct().size)
        assertTrue(s.swap(0,false))
        assertNotEquals(first[0],s.wall[0])
        assertEquals(first.drop(1),s.wall.drop(1))
        val pending=s.pack()
        val t=screening(2)
        t.restore(pending)
        assertEquals(s.wall,t.wall)
        assertEquals(s.counts.toList(),t.counts.toList())
        assertTrue(t.open(false))
        assertEquals(3,t.wall.size)
        assertFalse(t.wall==s.wall)
        assertEquals(t.wall.toList(),t.accept())
        assertTrue(t.wall.isEmpty())
        assertTrue(t.accept().isEmpty())
    }

    @Test fun manyPlatesRequirePermissionAndNoEmptyGrid() {
        val s=screening(9)
        s.select(0)
        repeat(23){s.adjust(0,1)}
        assertFalse(s.open(false))
        assertTrue(s.wall.isEmpty())
        assertTrue(s.open(true))
        assertEquals(s.size,s.wall.size)
        assertTrue(s.size>10)
        s.discard()
        assertTrue(s.wall.isEmpty())
        repeat(27){s.adjust(0,-1)}
        assertTrue(s.counts.all { it>=0 })
        if(s.size==0) assertFalse(s.open(true))
    }
}
