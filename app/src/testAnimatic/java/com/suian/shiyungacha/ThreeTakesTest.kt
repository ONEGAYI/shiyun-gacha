package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class ThreeTakesTest {
    @Test fun theSceneOwnsOneClockEvenWhenTheDishChanges() {
        val scene=BoardChoice.MORNING
        val clock=BoardTiming(File("../tools/"+scene.sheet).readText(),scene)
        assertEquals("triptych/take1.csv",scene.sheet)
        assertEquals("triptych/t1.ogg",scene.sound)
        assertEquals("第一筷，给你",scene.title)
        assertEquals(BreakfastShow.MORNING,scene.show)
        val dishes=scene.dishes
        assertEquals(DishReveal.entries,dishes)
        assertEquals(listOf("晨光  茶叶蛋","晨光  鲜肉包","晨光  水蒸蛋"),dishes.map(scene::label))
        assertEquals(listOf(null,"triptych/title2.png","triptych/title3.png"),dishes.map { it.ink })
        for (dish in dishes) {
            assertSame(dish,clock.scene.select(dish.id))
            assertSame(scene,clock.scene)
        }
        assertEquals(DishReveal.TEA_EGG,scene.select(-1))
        assertEquals(DishReveal.TEA_EGG,scene.select(999))
        val classic=BoardChoice.CLASSIC
        assertEquals("animatic/timing.csv",classic.sheet)
        assertNull(classic.sound)
        assertEquals(DishReveal.TEA_EGG,classic.select(3))
    }

    @Test fun allDishesRunTheSame684Exposures() {
        val reference=File("../tools/triptych/take1.csv").readText()
        val master=BoardTiming(reference, BoardChoice.MORNING)
        for (dish in master.scene.dishes) {
            assertEquals(dish,master.scene.select(dish.id))
            val t=BoardTiming(File("../tools/"+master.scene.sheet).readText(),master.scene)
            assertEquals(683,t.last)
            assertEquals(11400,t.durationMs)
            assertEquals(22f,t.source(0f),0f)
            assertEquals(22f,t.source(-1f),0f)
            assertEquals(FirstLight.Source.FILM,FirstLight.source(t.source(0f),null))
            assertTrue(t.frame("dive")-t.frame("island")>=48)
            assertEquals(270,t.frame("handle"))
            assertEquals(334,t.frame("glass"))
            assertEquals(288f,t.source(334f),0f)
            assertEquals(443,t.frame("dish"))
            assertEquals(561f,t.source(t.last.toFloat()),0f)
            assertTrue((0 until t.last).all { t.source(it+1f)>t.source(it.toFloat()) })
            assertEquals((0..683).toList(),t.selection("all"))
            for(f in 0..683) {
                assertEquals(master.source(f.toFloat()),t.source(f.toFloat()),0f)
                assertEquals(f,t.sealFrame(f))
            }
        }
    }
}
