package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

class FirstLightTest {
    @Test fun theTableStaysInPlaceUntilTheSteamHidesTheJoin() {
        assertEquals(1f,FirstLight.zoom(0f),1e-5f)
        assertEquals(0f,FirstLight.lift(0f),1e-5f)
        assertEquals(0f,FirstLight.cover(0f),1e-5f)
        assertTrue(FirstLight.zoom(17f)>1.2f)
        assertTrue(FirstLight.lift(12f) in .02f.. .09f)
        for (fps in listOf(30,60)) {
            val step=60f/fps
            val a=FirstLight.JOIN
            assertTrue(a in 20f..26f)
            assertEquals(1f,FirstLight.cover(a-step),1e-5f)
            assertEquals(1f,FirstLight.cover(a+step),1e-5f)
        }
        // 30 Hz 时也要看得到卷边向镜头逼近，别让相邻采样直接横跨整个盖面。
        for(i in 2..20) assertTrue(FirstLight.cover(i.toFloat())-FirstLight.cover(i-2f)<.18f)
        assertEquals(0f,FirstLight.cover(40f),1e-5f)
    }

    @Category(BakedAssets::class)
    @Test fun followOneSparkOutOfTheLidAndIntoTheOriginalDrop() {
        val rail=Rail(File(Original.stage,"rail.bin").readBytes())
        val row=FloatArray(rail.stride)
        val n=FirstLight.JOIN
        rail.sample(n,row)
        assertEquals(row[16]-360f,FirstLight.x(n),1f)
        assertEquals(800f-row[17],FirstLight.y(n),1f)
        assertTrue(FirstLight.y(17f)>FirstLight.y(8f)+250f)
        rail.sample(n+1,row)
        val start=FirstLight.y(n)-FirstLight.y(n-1)
        val end=800f-row[17]-FirstLight.y(n)
        assertTrue(start<0f && end<0f)
        assertEquals(end,start,6f)
    }

    @Test fun theSteamKeepsMovingThroughARepriseAndResetsForANewDish() {
        val mist=ResultSteam()
        assertEquals(9.35f,mist.reveal(7L,500_000_000L),.0001f)
        assertEquals(19.35f,mist.reveal(7L,10_500_000_000L),.0001f)
        assertEquals(19.55f,mist.seconds(10_700_000_000L),.0001f)
        assertEquals(9.35f,mist.reveal(8L,10_800_000_000L),.0001f)
        // 新建组件还没绘过旧结果的情况。
        assertEquals(9.35f,ResultSteam().seconds(10_800_000_000L),.0001f)
    }

    @Test fun replayKeepsThePreviousDishOnlyBehindTheRisingSteam() {
        val old=Draw(1L,Meal.BREAKFAST,"豆浆油条",Quality.SAVER)
        val next=Draw(2L,Meal.BREAKFAST,"茶叶蛋",Quality.FINE)
        assertNull(FirstLight.reprise(null,next))
        assertNull(FirstLight.reprise(old,old))
        assertNull(FirstLight.reprise(old.copy(meal=Meal.LUNCH),next))
        assertEquals(false,FirstLight.reprise(old,next))
        assertEquals(true,FirstLight.reprise(next,old))
        assertEquals(FirstLight.Source.MARKET,FirstLight.source(0f,null))
        assertEquals(FirstLight.Source.RESULT,FirstLight.source(2f,false))
        assertEquals(FirstLight.Source.FILM,FirstLight.source(FirstLight.JOIN,true))
        assertEquals(FirstLight.Source.FILM,FirstLight.source(471f,null))
    }
}
