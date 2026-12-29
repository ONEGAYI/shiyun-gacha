package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import kotlin.math.sqrt
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

@Category(BakedAssets::class)
class HeroShotTest {
    private val film = FilmSample { File(Original.stage,it).readBytes() }

    private fun shot(n:Float, egg:Boolean=true, aspect:Float=.45f): FloatArray {
        film.at(n,egg,hero=true,aspect=aspect)
        return film.pose.copyOf()
    }

    private fun mesh(name:String) = StageMesh.parse(File(Original.stage,"acting/$name.glb").readBytes())

    private class Box {
        var left=Float.MAX_VALUE; var right=-Float.MAX_VALUE
        var top=Float.MAX_VALUE; var bottom=-Float.MAX_VALUE
        var floor=Float.MAX_VALUE; var near=Float.MAX_VALUE
    }

    private fun bounds(p:FloatArray, i:Int, model:StageMesh):Box {
        val box=Box()
        val xyz=model.xyz.asFloatBuffer()
        val q=FloatArray(3)
        val a=13+16*i
        repeat(model.vertexCount) {
            val x=xyz.get(); val y=xyz.get(); val z=xyz.get()
            Sensor.project(p,i,x,y,z,q)
            box.left=minOf(box.left,q[0]); box.right=maxOf(box.right,q[0])
            box.top=minOf(box.top,q[1]); box.bottom=maxOf(box.bottom,q[1])
            box.near=minOf(box.near,q[2])
            box.floor=minOf(box.floor,p[a+1]*x+p[a+5]*y+p[a+9]*z+p[a+13])
        }
        return box
    }

    @Test fun revealIsAPhysicalDollyWithRoomForTypeAndControls() {
        val shell=mesh("shell")
        for (egg in listOf(true,false)) {
            val model=mesh(if(egg) "egg" else "token")
            for (aspect in listOf(.45f,9f/16f)) {
                val p=shot(471f,egg,aspect)
                val box=bounds(p,if(egg) 3 else 4,model)
                val width=(box.right-box.left)/(1600*aspect)
                if (egg) assertTrue("蛋宽 $width",width in .60f.. .70f)
                assertTrue(p[1]<2f && p[2]<2.5f && p[10] in .15f.. .32f)
                assertEquals(360f,(box.left+box.right)/2,12f)
                assertEquals(864f,(box.top+box.bottom)/2,16f)
                assertTrue(box.top>=560f && box.bottom<=1168f)
                assertEquals(box.near,film.lens[0],.10f)
                // 前壁所有投影到主体宽度内的点，都须在它的下方。
                val xyz=shell.xyz.asFloatBuffer()
                val q=FloatArray(3)
                var front=Float.MAX_VALUE
                repeat(shell.vertexCount) {
                    Sensor.project(p,0,xyz.get(),xyz.get(),xyz.get(),q)
                    if (q[2]<box.near && q[0] in box.left..box.right) front=minOf(front,q[1])
                }
                assertTrue(front.isFinite() && front<Float.MAX_VALUE && front>box.bottom+30f)
            }
        }
    }

    @Test fun lidSticksThenRecoilsAndCatchesTwiceBeforeFocusLeavesIt() {
        val impact=shot(288f)
        assertArrayEquals(impact,shot(290f),.00001f)
        assertTrue(abs(impact[1]-shot(293f)[1]) in .01f.. .12f)
        assertArrayEquals(shot(330f),shot(334f),.00001f)
        assertArrayEquals(shot(345f),shot(347f),.00001f)
        val lid=mesh("lid")
        fun blur(n:Float):Float {
            val d=bounds(shot(n),1,lid).near
            return .5f*film.lens[1]*(1-film.lens[0]/d)
        }
        assertTrue(abs(blur(345f))<2f)
        assertTrue(blur(360f)<-18f && blur(368f)<-30f)
        assertTrue(bounds(shot(374f),1,lid).top>=1600f)
    }

    @Test fun eggCompressesAgainstThePlateWithoutLosingVolumeButTokenStaysRigid() {
        val model=mesh("egg")
        val contact=bounds(shot(402f),3,model)
        val p=shot(404f)
        val pressed=bounds(p,3,model)
        assertEquals(contact.floor,pressed.floor,.001f)
        assertTrue(p[74]<1.112f)
        val det=p[61]*(p[66]*p[71]-p[67]*p[70])-p[65]*(p[62]*p[71]-p[63]*p[70])+
            p[69]*(p[62]*p[67]-p[63]*p[66])
        assertEquals(1f,det,.001f)
        assertArrayEquals(shot(402f,false).copyOfRange(77,93),shot(405f,false).copyOfRange(77,93),.00001f)
    }

    @Test fun shutterUsesTheNewCameraAndTheMovingSubjectAtBothEnds() {
        fun y(p:FloatArray)=FloatArray(3).also { Sensor.project(p,3,.08f,.18f,0f,it) }
        val a=y(shot(402f)); val b=y(shot(404f))
        val p=shot(403f); val c=y(p)
        val x=(c[0]-360f)/p[12]; val up=(800f-c[1])/p[12]
        fun row(i:Int)=film.objectMotion.rows[i].let { it[0]*x+it[1]*up+it[2]+it[3]/c[2] }
        assertEquals((a[1]-b[1])*film.lens[2]/2,row(1)-up*row(2),.55f)
    }

    @Test fun contactClearsTheRisingPorcelainEvenAtMaximumSpread() {
        val egg=mesh("egg")
        for (step in 0..8) {
            val p=shot(402f+step*.25f)
            val points=egg.xyz.asFloatBuffer()
            var gap=1f
            repeat(egg.vertexCount) {
                val x=points.get(); val y=points.get(); val z=points.get()
                fun axis(i:Int)=x*p[i]+y*p[i+4]+z*p[i+8]+p[i+12]
                val u=axis(61); val v=axis(63)
                val r=sqrt(u*u+v*v)
                // 与 players/check.py 一致的碟心和首段斜坡。
                val floor=.894f+.002f*((r-.144f)/.060f).coerceIn(0f,1f)
                gap=minOf(gap,axis(62)-floor)
            }
            assertTrue("盘面间隙 $gap",gap in -.00001f.. .001f)
        }
    }

    @Test fun fractionalShutterAndDirectSeekStayOnTheRightShot() {
        for(n in listOf(251.25f,251.75f)) {
            Original.compare(shot(n),if(n<251.5f)251 else 252)
            assertTrue(film.viewMotion.rows.all { row -> row.all { abs(it)<60f } })
        }
        val end=shot(471f)
        for(step in 480..942) {
            val p=shot(step*.5f)
            if(step in 852..868) assertTrue(film.actor[3]>0f) // 最后一小段滚动
            assertTrue(p.all { it.isFinite() } && film.lens.all { it>0f && it.isFinite() })
            assertTrue(film.objectMotion.rows.all { row -> row.all { it.isFinite() } })
        }
        assertArrayEquals(end,film.pose,0f)
    }
}
