package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class WeatherTest {
    @Test fun nearDropsMarkTheOvertakeButDoNotWashOutTheIslandOrTheTitle() {
        assertEquals(0f,weatherWeight(109f,1f),.001f)
        assertEquals(0f,weatherWeight(230f,1f),.001f)
        assertTrue(weatherWeight(148f,.25f)<.4f)
        assertTrue(weatherWeight(191f,1f)>weatherWeight(209f,1f)*1.35f)
        assertTrue(weatherWeight(191f,1f)>.80f)
        for (i in 1..471) {
            val w=weatherWeight(i.toFloat(),1f)
            assertTrue(w in 0f..1f)
            assertTrue(kotlin.math.abs(w-weatherWeight(i-1f,1f))<.09f)
        }
    }
}
