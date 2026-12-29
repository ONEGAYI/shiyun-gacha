package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import kotlin.math.hypot
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

@Category(BakedAssets::class)
class BasketLensTest {
    private val lens=BasketLens(
        BoardTiming(java.io.File("../tools/triptych/take1.csv").readText(),BoardChoice.MORNING),
        Rail(java.io.File(Original.stage,"acting/acting.bin").readBytes(),240,471,Rail.ACTING)
    )
    private val clock=BoardTiming(File("../tools/triptych/take1.csv").readText(),BoardChoice.MORNING)
    private val film=FilmSample(null,BreakfastShow.MORNING){ File(Original.stage,it).readBytes() }
    private val wall=listOf("buns","wontons","tea_egg","yogurt")
    private fun at(ms:Float,h:Float=800f) = Serving(lens,wall,h,ms,0f).places.first().item?.pose
    private fun shot(f:Int,h:Float=800f)=at((f-clock.frame("dish"))/.06f,h)

    @Test fun theBasketIsStillSteamingBeforeTheMealBecomesReadable(){
        assertNull(shot(442))
        assertNull("镜头尚在掠过前沿，不应有整盘食物",shot(447))
        assertTrue(shot(457)!!.opacity in .06f.. .56f)
        assertTrue(shot(465)!!.opacity in .58f.. .98f)
        assertEquals(1f,shot(474)!!.opacity,0f)
    }

    @Test fun plateAndFourEdgePointsTrackActualMorningCameraBeforeLifting(){
        val camera=TrayGLCamera()
        for(h in listOf(640f,800f)){
            for (f in 455..472) {
                val pose=shot(f,h)!!
                film.at(clock.source(f.toFloat()),true,true,.45f)
                val xy=FloatArray(3)
                camera.set(pose,h)
                for((x,z) in listOf(0f to 0f,.5f to 0f,-.5f to 0f,0f to .5f,0f to -.5f)){
                    // 篦面在原碟足上方 .020 (models.mat)。
                    Sensor.project(film.pose,2,x*.944f,-.064f+.020f,z*.944f,xy)
                    fun q(i:Int)=x*camera.eye[i]+z*camera.eye[i+6]
                    val a=camera.clip
                    val d=pose.depth-q(2)
                    val sx=180f*(1+(q(0)*a[0]+q(2)*a[8]+a[12])/d)
                    val sy=h*.5f*(1-(q(1)*a[5]+q(2)*a[9]+a[13])/d)
                    assertEquals("x F$f ($x,$z)",xy[0]*.5f,sx,.25f)
                    assertEquals("y F$f ($x,$z)",xy[1]*h/1600f,sy,.25f)
                }
                assertEquals(0f,pose.lift,0f)
            }
        }
        assertTrue(shot(472)!!.width>1.37f*shot(455)!!.width)
    }

    @Test fun handTakesOverContinuouslyWithoutRetimingTheLanding(){
        val seat=PlaceSettings(4,800f).seat(0,0f)
        assertTrue(at(810f)!!.lift>40f)
        var before=at(240f)!!
        for(t in 241..1900){
            val p=at(t.toFloat())!!
            assertTrue("盘沿跳变 $t",abs(p.width-before.width)<.85f)
            assertTrue("盘底跳变 $t",hypot(p.x-before.x,p.y-before.y)<1.65f)
            assertTrue("角度跳变 $t",abs(p.pitch-before.pitch)<.14f && abs(p.yaw-before.yaw)<.16f)
            if(t>=1050)assertEquals(TableService.serve(t.toFloat(),0,4,seat.x,seat.foot,seat.width,800f),p)
            before=p
        }
    }
}
