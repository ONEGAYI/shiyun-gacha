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

    private fun shot(n:Float):Array<FloatArray> {
        actor.at(n,pose,track)
        return actor.rows
    }

    @Test fun pinchFollowsTheMovingBambooHandleInsteadOfTheOldStar() {
        pose[41]=0f
        val tips=shot(240f)
        assertEquals(360f,(tips[0][0]+tips[1][0])*.5f,1f)
        assertEquals(800f,(tips[0][1]+tips[1][1])*.5f,6f)
        assertTrue(tips[0][2]>2.5f && tips[1][2]<2.5f)
        pose[41]=.125f
        val lifted=shot(246f)
        assertEquals(460f,(lifted[0][0]+lifted[1][0])*.5f,1f)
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
            val rods=shot(n.toFloat())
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

    @Test fun everyDishGetsTheSameEmptyTipsAndPlatePushWithoutAStealOrGarnish() {
        track[16]=460f; track[17]=398f
        for(i in 45..60 step 5) pose[i]=1f
        pose[58]=.894f
        for (step in 220..5610) {
            val n=step/10f
            val actual=shot(n)
            if (n in 420f..461f) assertEquals(1f,actual[3][0],0f)
            if (n>488f || n<91f || (n>264f && n<390f))
                assertTrue("n=$n",actual.all { row -> row.all { it==0f } })
        }
    }
}
