package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class ThreeTakesTest {
    @Test fun onlyTheThreeBundledCutsCanBeSelected() {
        val names=listOf("茶叶蛋","鲜肉包","水蒸蛋")
        assertEquals("揭盖见鲜",BoardChoice.select(true,3).title)
        for(i in names.indices) {
            val take=BoardChoice.select(true,i+1)
            assertEquals(i+1,take.id)
            assertEquals(names[i],take.dish)
            assertEquals("triptych/take${i+1}.csv",take.sheet)
            assertEquals("triptych/t${i+1}.ogg",take.sound)
        }
        assertEquals(1,BoardChoice.select(true,-1).id)
        assertEquals(1,BoardChoice.select(true,999).id)
        assertEquals("animatic/timing.csv",BoardChoice.select(false,3).sheet)
        assertNull(BoardChoice.select(false,3).sound)
    }

    @Test fun theReviewedCutsShowTheirRealEditionsWithoutChangingTheTakeIds() {
        val labels=BoardChoice.entries.drop(1).map { it.label }
        assertEquals(listOf("18.2  茶叶蛋","16.2  鲜肉包","16.3  水蒸蛋"),labels)
    }

    @Test fun threeDifferentReadingsFromAboveTheCloudsNotTheMarket() {
        val durations = listOf(684,756,744)
        val times = (1..3).map { cut ->
            val cues = File("../tools/triptych/take$cut.csv").readText()
            BoardTiming(cues)
        }
        times.forEachIndexed { i,t ->
            assertEquals(durations[i], t.last+1)
            assertEquals(22f,t.source(0f),0f)
            assertEquals(22f,t.source(-1f),0f)
            assertEquals(FirstLight.Source.FILM,FirstLight.source(t.source(0f),null))
            assertTrue(t.frame("dive")-t.frame("island")>=48)
            assertEquals(270,t.frame("handle"))
            assertEquals(334,t.frame("glass"))
            assertEquals(288f,t.source(334f),0f)
            assertEquals(561f,t.source(t.last.toFloat()),0f)
            assertEquals(durations[i]*1000,60*t.durationMs)
            assertTrue((0 until t.last).all { t.source(it+1f)>t.source(it.toFloat()) })
            assertEquals((0..t.last).toList(),t.selection("all"))
        }
        for(beat in listOf("click","dive","touch","peek","pounce")) {
            assertEquals("每版的 $beat 都有自己的节奏",3,times.map { it.frame(beat) }.distinct().size)
        }
        assertTrue(times[1].frame("pounce")-times[1].frame("lean")>=24)
        assertTrue(times[2].frame("stars")>times[2].frame("touch"))
    }
}
