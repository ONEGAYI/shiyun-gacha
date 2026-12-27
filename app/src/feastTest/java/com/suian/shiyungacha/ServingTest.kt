package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class ServingTest {
    private val meal=listOf("buns","wontons","tea_egg","yogurt")
    private val end=TableService.span(meal.size)

    @Test fun replacementHasOneCarrierAndThreePerfectlyStationaryNeighbors(){
        val next=meal.toMutableList().also { it[0]="shaomai" }
        val before=Serving(meal,800f,null,0f)
        val after=Serving(next,800f,null,0f)
        for (ms in 0..TableService.exchangeMs.toInt() step 5){
            val shot=Serving(next,800f,null,0f,0,"buns",ms.toFloat())
            assertEquals(before.places.drop(1),shot.places.drop(1))
            val active=shot.items.filter { it.key=="buns" || it.key=="shaomai" }
            assertTrue(active.size<=1)
            if(active.isNotEmpty()){
                assertEquals(active.single(),shot.items.last())
                if(ms==0) assertEquals(before.places.first().item,active.single())
                if(ms==TableService.exchangeMs.toInt()) assertEquals(after.places.first().item,active.single())
                if(ms<450) assertEquals("buns",active.single().key)
                if(ms>850) assertEquals("shaomai",active.single().key)
            }
        }
        assertEquals(before.items,Serving(meal,800f,end,0f).items)
    }

    @Test fun noPhantomPlatesOrRepeatedTouchesOnSkipSeekOrRestore(){
        val bell=Touchdowns()
        assertTrue(Serving(meal,800f,-100f,0f).items.isEmpty())
        val contacts=mutableListOf<Int>()
        for(ms in 0..end.toInt() step 17) {
            val shot=Serving(meal,800f,ms.toFloat(),0f)
            for (place in shot.places) repeat(2) {
                if(bell.strike(place)) contacts.add(place.index)
            }
        }
        assertEquals(meal.indices.toList(),contacts)
        val fresh=Touchdowns()
        assertFalse(Serving(meal,800f,null,0f).places.any(fresh::strike))
        val replace=Touchdowns()
        var n=0
        for(ms in 0..TableService.exchangeMs.toInt() step 16) {
            val shot=Serving(meal,800f,null,0f,3,"soy_milk",ms.toFloat())
            for (place in shot.places) if(replace.strike(place)){
                assertEquals(3,place.index)
                assertEquals("yogurt",place.item?.key)
                assertTrue(place.item!!.pose.lift==0f)
                n++
            }
        }
        assertEquals(1,n)
    }

    @Test fun scrollingFollowsTheOccupiedRowAndStopsBeforeEachLanding(){
        val dishes=List(17){meal[it%meal.size]}
        for(h in listOf(640f,800f)) {
            for(i in dishes.indices) {
                val at=TableService.hit(i,dishes.size)
                val a=Serving(dishes,h,at,0f)
                val b=Serving(dishes,h,at-40f,0f)
                assertEquals(a.scroll,b.scroll,.01f)
                val seat=a.places.single { it.index==i }.seat
                assertTrue(seat.foot>180 && seat.caption+44<h-101)
            }
            assertEquals(PlaceSettings(dishes.size,h).limit,Serving(dishes,h,TableService.span(dishes.size),0f).scroll,.01f)
            assertEquals(0f,Serving(dishes,h,null,0f).scroll,.01f)
        }
    }
}
