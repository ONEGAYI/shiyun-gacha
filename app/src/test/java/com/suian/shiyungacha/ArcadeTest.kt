package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class ArcadeTest {
    @Test fun indexNotMealDeterminesTheMoveInEitherDirection() {
        val choices = listOf("一", "一", "九", "夜", "晨", "二", "无")
        for (i in 0 until choices.lastIndex) {
            val halfway = Arcade.sample(i + .5f, choices.size)
            assertEquals(i,halfway.left)
            assertEquals(i + 1,halfway.right)
            assertEquals(0f,halfway.postX,.001f)
            assertEquals(-halfway.x(i),halfway.x(i+1),.001f)
            assertEquals(Arcade.sample(.61f, choices.size).x(1), Arcade.sample(i+.61f,choices.size).x(i+1),.001f)
        }
        for (i in choices.indices) assertEquals(0f, Arcade.sample(i.toFloat(), choices.size).x(i),.0001f)
    }

    @Test fun crossingAWaypointOrReversingNeverPopsTheParkedHero() {
        val before = Arcade.sample(.99999f, 4)
        val after = Arcade.sample(1.00001f, 4)
        assertEquals(before.x(1),after.x(1), .0001f)
        assertEquals(before.yaw(1),after.yaw(1),.01f)
        assertTrue(before.postX < -1.35f && after.postX > 1.35f)
        assertEquals(0, Arcade.sample(-.1f, 4).left)
        assertEquals(3, Arcade.sample(3.1f, 4).right)
        assertEquals(0, Arcade.sample(0f,1).right)
    }

    @Test fun theSharedOccluderCrossesTheLensFasterThanTheTable() {
        val a = Arcade.sample(.44f,3)
        val b = Arcade.sample(.56f,3)
        assertTrue(a.postX > 0 && b.postX < 0)
        assertTrue(Arcade.POST_DEPTH > 1f)
        assertTrue(Arcade.PITCH > 2.8f)
    }

    @Test fun pillarCoversEveryRayThatCanCrossTheSplit() {
        for (aspect in listOf(.40f,.41f,.45f,.50f,.5625f)) {
            val lens = Portico(aspect)
            for (i in 0..32) {
                val y=i/32f
                assertTrue("pillar must reach bottom or top",lens.intersectionY(y) in Pavilion.BASE..Pavilion.TOP)
                val border=lens.edge(.5f,y)
                assertTrue(lens.halfWidth>=border-.0001f)
                assertTrue(border>0f)
                assertTrue(lens.drawLeft(-border+.001f))
                assertTrue(lens.drawRight(border-.001f))
            }
            assertFalse(lens.drawRight(Arcade.PITCH/2f))
            assertFalse(lens.drawLeft(-Arcade.PITCH/2f))
        }
    }

    @Test fun theHeroKeepsMovingWhenTwoGestureSamplesFallOnOneVsync() {
        val slide = RailFilter()
        assertEquals(0f, slide.sample(0f,0),.0f)
        var pos = 0f
        for (i in 1..40) {
            val target = ((i+1)/2)*.035f
            val next = slide.sample(target,16_666_667L*i)
            assertTrue(next>pos && next<=target)
            assertTrue(target-next<.043f)
            pos = next
        }
        assertTrue(slide.sample(.60f, 700_000_000L)<pos)
        for (i in 43..60) pos=slide.sample(.50f,16_666_667L*i)
        assertEquals(.5f, pos,.0001f)
        assertEquals(2f,slide.sample(2f, 3_500_000_000L),.0f)
    }
}
