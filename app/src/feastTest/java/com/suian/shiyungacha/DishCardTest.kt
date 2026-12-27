package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DishCardTest {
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
