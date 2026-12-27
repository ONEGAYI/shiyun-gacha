package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class PlaceSettingsTest {
    @Test fun everyPlateSharesOneAnchorWithItsWellAndLabel() {
        for (h in listOf(580f, 594f, 640f, 720f, 800f, 820f)) for (count in listOf(1,2,3,4,6,11,30)) {
            val rail = PlaceSettings(count,h)
            val cells = (0 until count).map { rail.seat(it,0f) }
            assertEquals(count, cells.map { it.x to it.foot }.distinct().size)
            for ((i,cell) in cells.withIndex()) {
                assertTrue(cell.x - cell.width*.55f > 1f)
                assertTrue(cell.x + cell.width*.55f < 359f)
                assertTrue(cell.foot > cell.width*.58f+rail.head-8f)
                assertTrue(cell.caption >= cell.foot + cell.width*.32f)
                assertTrue(cell.caption+45f <= h-rail.tail+rail.limit)
                assertEquals(cell.foot-rail.limit,rail.seat(i,rail.limit).foot,.001f)
                assertTrue(rail.follow(i) in 0f..rail.limit)
                if(i>0) assertTrue(rail.follow(i-1)<=rail.follow(i))
            }
            if(count<=4)assertEquals(0f,rail.limit,0f)
            if(count>7)assertTrue(rail.limit>0f)
        }
    }
    @Test fun tallestCupInMotionClearsTheHeaderAndPrecedingAction(){
        for(h in 580..840 step 2) for(n in listOf(1,2,3,4,5,6,11,20)) {
            val rail=PlaceSettings(n,h.toFloat())
            val cells=(0 until n).map { rail.seat(it,0f) }
            val lines=cells.groupBy { it.foot }
            assertEquals((n+1)/2,lines.size)
            var top=rail.head
            for(row in lines.values) {
                for(cell in row) {
                    val why="height=$h n=$n w=${cell.width} y=${cell.foot} top=$top"
                    assertTrue(why,cell.foot-.8f*cell.width>=top+3.99f)
                    assertTrue(why,cell.caption+45f<=h-rail.tail+rail.limit+.01f)
                }
                top=row.maxOf { it.caption+42f }
            }
        }
        val seat=PlaceSettings(4,800f).seat(0,0f)
        assertEquals(151f,seat.width,0f)
        assertEquals(267.8f,seat.foot,.1f)
    }

    @Test fun followCameraBringsEachNewRowIntoTheVisibleAreaBeforeContact() {
        for (n in listOf(5,7,11,20)) {
            val rail=PlaceSettings(n,762f)
            for(i in 0 until n) {
                val seat=rail.seat(i,rail.follow(i))
                assertTrue(seat.foot > rail.head+40f)
                assertTrue(seat.caption+42f <= 762f-rail.tail)
            }
        }
    }
}
