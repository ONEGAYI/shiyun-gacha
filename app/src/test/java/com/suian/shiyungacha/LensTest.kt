package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category
import kotlin.math.abs

class LensTest {
    private fun camera(x:Float=0f,z:Float=0f,f:Float=800f,actorX:Float=0f) =
        FloatArray(Rail.ACTING).apply {
            this[0]=x; this[2]=z; this[12]=f
            this[3]=1f; this[7]=1f; this[11]=1f
            this[29]=1f; this[34]=1f; this[39]=1f; this[44]=1f
            this[41]=actorX
        }

    private fun vel(m: Exposure, x:Float, depth:Float):Float {
        fun row(i:Int) = m.rows[i][0]*x + m.rows[i][2] + m.rows[i][3]/depth
        return row(0)-x*row(2)
    }

    @Test fun motionHasDepthAndFocalVelocity() {
        val m=Exposure()
        m.set(camera(-.5f),camera(),camera(.5f),.25f)
        assertEquals(-100f,vel(m,.1f,2f),.002f)
        assertEquals(-10f,vel(m,.1f,20f),.002f)
        m.set(camera(f=790f),camera(),camera(f=810f),.25f)
        assertEquals(1f,vel(m,.2f,5f),.002f)
        m.set(camera(z=.5f),camera(),camera(z=-.5f),.25f)
        assertEquals(10f,vel(m,.2f,4f),.002f)
    }

    @Test fun lidAndBackdropDoNotShareAnInventedPan() {
        val m=Exposure()
        val early=camera(-.5f,actorX=-.5f)
        val late=camera(.5f,actorX=.5f)
        m.set(early,camera(),late,.25f,29)
        assertEquals(0f,vel(m,.23f,3f),.002f)
        m.set(camera(actorX=-.1f),camera(),camera(actorX=.1f),.25f,29)
        assertEquals(20f,vel(m,0f,2f),.002f)
    }

    @Category(BakedAssets::class)
    @Test fun openingAndClosingTheShutterCannotCrossTheCut() {
        val s=FilmSample { name -> java.io.File(Original.stage,name).readBytes() }
        for (n in 0..471) {
            s.at(n.toFloat(),true)
            Original.compare(s.pose,n)
            assertTrue(s.viewMotion.rows.all { r->r.all { it.isFinite() } })
            assertTrue(s.objectMotion.rows.all { r->r.all { it.isFinite() } })
            if(n in 251..252)
                assertTrue("F$n 两机位不能拖成一道线", abs(vel(s.viewMotion,0f,s.lens[0]))<60f)
        }
        s.at(190f,true)
        val flow=s.viewMotion
        assertTrue("俯冲有横向曝光",abs(vel(flow,.17f,8f))>1f)
        assertNotEquals(s.shutterStar[1],s.shutterStar[3],.5f)
        for (n in 240..249) {
            s.at(n.toFloat(),true)
            for (i in 0..3) assertEquals(s.track[16+i%2],s.shutterStar[i],.001f)
        }
        s.at(328f,true)
        assertTrue(s.actor[3]>.9f)
        s.at(400f,true)
        assertTrue(s.actor[3] in .1f.. .31f)
        s.at(445f,true)
        assertEquals(0f,s.actor[3],.001f)
    }
}
