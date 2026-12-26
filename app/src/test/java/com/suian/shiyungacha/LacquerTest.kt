package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class LacquerTest {
    private val actor=Lacquer()
    private val track=FloatArray(40)
    private val pose=FloatArray(93).apply {
        this[0]=-.00661f; this[1]=1.20548f; this[2]=2.5022f
        this[3]=1f; this[7]=1f; this[11]=1f; this[12]=2000f
        for (i in 29..44 step 5) this[i]=1f
    }

    private fun shot(cut:Int,n:Float):Array<FloatArray> {
        actor.at(cut,n,pose,track)
        return actor.rows
    }

    @Test fun pinchFollowsTheMovingBambooHandleInsteadOfTheOldStar() {
        for (cut in 1..2) {
            pose[41]=0f
            val tips=shot(cut,240f)
            assertEquals(360f,(tips[0][0]+tips[1][0])*.5f,1f)
            assertEquals(800f,(tips[0][1]+tips[1][1])*.5f,6f)
            assertTrue(tips[0][2]>2.5f && tips[1][2]<2.5f)
            pose[41]=.125f
            val lifted=shot(cut,246f)
            assertEquals(460f,(lifted[0][0]+lifted[1][0])*.5f,1f)
        }
    }

    @Test fun tipsClearTheEggAndRideTheRightRimFromPauseToStop() {
        for (i in 45..60 step 5) pose[i]=1f
        // TableAct 第一版定机：俯角 26°、偏航 8°、距离 2.40。右缘取实拍轨道
        // 及 egg.glb 全顶点水平极值向上取整，检验最靠蛋一侧的筷尖外边。
        floatArrayOf(.286211f,2.214091f,2.171113f,
            .990268f,0f,-.139173f,-.061009f,.898794f,-.434105f,
            .125088f,.438371f,.890047f,1780f).copyInto(pose)
        pose[58]=.894f
        fun checkRim(n:Int,x:Float,z:Float,eggRight:Float) {
            pose[57]=x; pose[59]=z
            val rods=shot(1,n.toFloat())
            for (i in 0..1) {
                val tip=rods[i]
                assertTrue(tip[0]-tip[3]>eggRight+17f)
                assertTrue(tip[0]+tip[3]<710f)
                val rim=FloatArray(3)
                if (i==0) Sensor.project(pose,2,.375f,.069f,-.263f,rim)
                else Sensor.project(pose,2,.415f,.069f,-.194f,rim)
                assertEquals(rim[0],tip[0],5f)
                assertEquals(rim[1],tip[1]+.5f*tip[3],5f)
            }
        }
        checkRim(420,-.074f,-.24f,556f)
        checkRim(426,-.074f,-.24f,556f)
        checkRim(444,-.0229f,.0415f,544f)
        checkRim(461,.024f,.29f,567f)
    }

    @Test fun theLidStopsTheTheftAndTheChopsticksCloseOnAir() {
        for (n in 5160..5410) {
            val tips=shot(2,n/10f)
            for (i in 0..1) assertTrue(tips[i][1]-tips[i][3]>=1100f)
        }
        val caught=shot(2,524f)
        val y=caught[0][1]
        assertTrue(y<1200f && caught[1][0]-caught[0][0]>100f)
        assertEquals(y,shot(2,528f)[0][1],2f)
        val snap=shot(2,531f)
        assertTrue(snap[0][1]<y && snap[1][0]-snap[0][0]<44f)
        assertTrue(shot(2,541f)[0][1]>1600f)
    }

    @Test fun aSingleRingLeavesTheTipsAndLandsInTheBowl() {
        pose[0]=0f; pose[1]=1.12f; pose[2]=2.5f
        pose[10]=.7f
        val grip=shot(3,414f)
        val heldY=grip[4][1]
        val gap=grip[1][0]-grip[0][0]
        assertTrue(heldY<700f && gap>grip[4][2]*2f)
        val drop=shot(3,419.999f)
        assertTrue(drop[1][0]-drop[0][0]>gap)
        assertEquals(360f,drop[4][0],.5f)
        assertEquals(800f,drop[4][1],.5f)
        assertEquals(57.6f,drop[4][2],.1f)
        assertEquals(0f,shot(3,420f)[4][2],0f)
        assertEquals(0f,shot(3,450f)[3][0],0f)
    }

    @Test fun oneShallotStaysBetweenTheTipsThroughTheDiveAndTheHook() {
        track[16]=460f; track[17]=398f
        for (n in 910..2600) {
            val tips=shot(3,n/10f)
            val ring=tips[4]
            assertTrue(ring[2]>10f)
            assertTrue(tips[0][0]<ring[0] && ring[0]<tips[1][0])
            assertTrue(tips[2][0]>0f && tips[2][1]<0f)
        }
        val hook=shot(3,240f)
        assertEquals(360f,hook[0][0],hook[0][3])
        assertEquals(800f,hook[0][1],hook[0][3])
        assertEquals(0f,shot(1,240f)[4][2],0f)
        assertEquals(0f,shot(3,288f)[3][0],0f)
    }
}
