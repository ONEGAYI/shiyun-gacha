package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.assertNull
import org.junit.Test

class DishCardTest {
    @Test fun signedDishSurvivesMenuEditsWithoutCollidingWithNamesModelsOrOtherPhotos() {
        val photo = "9b9ae224-54e4-460e-8153-22c46372ae14.jpg"
        val title = "烧卖🍤_A+B｜小份,面/米"
        val key = DishCard.key("old-0-7", title, photo)
        assertTrue(key.matches(Regex("card2_[a-z0-9_]+")))
        assertEquals(title, DishCard.title(key))
        assertEquals("old-0-7", DishCard.id(key))
        assertEquals(photo, DishCard.photo(key))
        assertNotEquals(key, DishCard.key("old-0-8", title, photo))
        assertNotEquals(key, DishCard.key("old-0-7", title))
        assertNotEquals(key, DishCard.key(title))
        assertEquals(title, DishCard.title(DishCard.key("a", title)))
        assertNull(DishCard.photo(DishCard.key("old-0-7", title)))
        assertNull(DishCard.id(DishCard.key(title)))
        assertNull(DishCard.title("card2_41_4a_ff"))
    }

    @Test fun dishKeyIsCanonicalLowercaseUtf8AndKeepsMenuTextIntact() {
        assertEquals("card_e99da22f41f09f8d9c", DishCard.key("面/A🍜"))
        for (title in listOf("番茄鸡蛋面", "A + B｜小份", "🧑‍🍳家的饭", "card_41")) {
            assertEquals(title, DishCard.title(DishCard.key(title)))
        }
    }

    @Test fun modelIdsAndMalformedCardsAreNotTitles() {
        for (key in listOf("tea_egg", "buns", "card_", "card_1", "card_XX", "card_ff", "card_4A")) {
            assertNull(key, DishCard.title(key))
        }
    }
}
