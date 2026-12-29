package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

@Category(BakedAssets::class)
class LidActTest {
    private val play=Rail(File(Original.stage,"acting/acting.bin").readBytes(),240,471,Rail.ACTING)
    private val hero=HeroShot(play)
    private val lid=StageMesh.parse(File(Original.stage,"acting/lid.glb").readBytes())

    private fun shot(n:Float,aspect:Float=.45f,egg:Boolean=true,board:Boolean=true):FloatArray {
        val p=FloatArray(Rail.ACTING)
        play.sample(n,p)
        hero.pose(n.coerceAtMost(471f),p,egg,aspect)
        if(board) LidAct.pose(n,p,aspect)
        return p
    }

    private fun project(p:FloatArray,x:Float=0f,y:Float=1.045f,z:Float=0f)=
        FloatArray(3).also { Sensor.project(p,1,x,y,z,it) }

    private fun top(p:FloatArray):Float {
        val points=lid.xyz.asFloatBuffer()
        val q=FloatArray(3)
        var top=Float.MAX_VALUE
        repeat(lid.vertexCount) {
            Sensor.project(p,1,points.get(),points.get(),points.get(),q)
            top=minOf(top,q[1])
        }
        return top
    }

    @Test fun holdTheImpactThenActuallyPullUpTwiceInOppositeDirections() {
        assertArrayEquals(shot(288f,board=false),shot(288f),0f)
        assertArrayEquals(shot(288f),shot(290f),0f)
        assertTrue(abs(shot(293f)[1]-shot(288f)[1])>.03f)
        fun center(n:Int)=project(shot(n.toFloat()))
        val a=center(317); val b=center(323)
        val c=center(338); val d=center(342)
        assertTrue("第一次滑向左下",a[1]-center(304)[1]>180f && a[0]<310f)
        assertTrue("从左侧抓回",b[1]<a[1]-85f && b[0]>a[0]+35f)
        assertTrue("另侧滑脱",c[1]>b[1]+200f && c[0]>430f)
        assertTrue("第二抓更短",c[1]-d[1] in 40f..80f && d[0]<c[0]-25f)
        assertTrue(d[1]>a[1])
        assertArrayEquals(b,center(327),.1f)
        assertArrayEquals(d,center(346),.1f)
        val fall=(348..372 step 4).map { center(it)[1] }.zipWithNext { x,y -> y-x }
        assertTrue(fall.zipWithNext().all { (x,y) -> y>x })
        assertTrue(top(shot(371f))<1600f && top(shot(374f))>=1600f)
        for(n in listOf(374f,378f,402f,471f,561f)) {
            assertArrayEquals(shot(n,board=false),shot(n),0f)
        }
    }

    @Test fun focusWaitsForTheReleaseAndJoinsTheFoodShot() {
        fun focus(n:Float):FloatArray {
            val p=shot(n)
            val lens=FloatArray(3)
            hero.focus(n,p,true,lens)
            LidAct.focus(n,p,lens)
            return lens
        }
        val p=shot(352f)
        assertEquals(project(p,0f,.931f)[2],focus(352f)[0],.02f)
        assertTrue(focus(360f)[0] in 5f..6.5f)
        assertArrayEquals(focus(364f),focus(364.1f),.001f)
    }

    @Test fun peekKeepsBothTheWeaveAndFoodInFocus() {
        for(egg in listOf(true,false)) {
            val p=shot(524f,egg=egg)
            val lens=FloatArray(3)
            hero.focus(471f,p,egg,lens)
            val food=lens[0]
            LidAct.focus(524f,p,lens)
            fun blur(depth:Float)=abs(.5f*lens[1]*(1f-lens[0]/depth))
            assertTrue(blur(food)<2f)
            assertTrue(blur(project(p,.42f,1f,.6f)[2])<3f)
        }
    }

    @Test fun oneTimidPeekInTheBottomRightBothRibsInFrameAndNoFoodMovement() {
        assertTrue(LidAct.visible(288f) && LidAct.visible(374f))
        assertFalse(LidAct.visible(402f) || LidAct.visible(471f) || LidAct.visible(543f))
        for(aspect in listOf(.45f,9f/16f)) for(egg in listOf(true,false)) {
            val base=shot(471f,aspect,egg)
            fun peek(n:Int)=shot(n.toFloat(),aspect,egg)
            for(n in 494..542) {
                assertTrue(LidAct.visible(n.toFloat()))
                val p=peek(n)
                for(i in p.indices) if(i !in 29..44) assertEquals(base[i],p[i],0f)
                assertTrue("n$n 不能挡住菜品",top(p)>=1264f)
            }
            assertTrue(top(peek(494))>1600f && top(peek(542))>1600f)
            val first=top(peek(510))
            assertTrue(first in 1400f..1510f && abs(first-top(peek(515)))<15f)
            val p=peek(524)
            assertTrue(top(p) in 1264f..1360f && project(p)[0]>480f)
            assertTrue(top(peek(532))<1360f && top(peek(539))>1500f)
            // 盖底两道压篾分别沿 x=±.42；两端应在玻璃内且有足够长度辨认。
            for(x in listOf(-.42f,.42f)) {
                val a=project(p,x,1f,.47f)
                val b=project(p,x,1f,.69f)
                assertTrue(a[0] in 0f..720f && b[0] in 0f..720f)
                assertTrue(a[1]<1600f && b[1]<a[1]-55f)
                assertTrue(b[2] in .1f..1f)
            }
        }
    }
}
