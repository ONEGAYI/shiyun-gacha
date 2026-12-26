package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import kotlin.math.sqrt
import org.junit.Assert.*
import org.junit.Test

class ServiceTest {
    private val rail=File(Original.generated.parentFile, "animatic/assets/animatic/board.bin").readBytes()
    private val lid=StageMesh.parse(File(Original.stage,"acting/lid.glb").readBytes())
    private val scene=BoardChoice.MORNING
    private val players=scene.dishes.map {
        FilmSample(rail,scene.show) { File(Original.stage,it).readBytes() }
    }
    private fun shot(cut:Int,n:Float):FloatArray {
        val movie=players[cut-1]
        movie.at(n,true,true)
        return movie.pose.copyOf()
    }

    private fun top(p:FloatArray):Float {
        val points=lid.xyz.asFloatBuffer()
        val q=FloatArray(3)
        var y=Float.MAX_VALUE
        repeat(lid.vertexCount) {
            Sensor.project(p,1,points.get(),points.get(),points.get(),q)
            y=minOf(y,q[1])
        }
        return y
    }

    @Test fun anActualServingSlideNotADigitalZoom() {
        val before=shot(1,426f)
        val after=shot(1,461f)
        val plate=FloatArray(3)
        fun edge(p:FloatArray):Float {
            Sensor.project(p,2,0f,.055f,.36f,plate)
            return plate[1]
        }
        assertTrue(after[59]-before[59]>.48f)
        assertTrue("要看得出送到面前",edge(after)-edge(before)>165f)
        for (i in 0..12) assertEquals("送到客人面前时镜头不动",before[i],after[i],.0001f)
        for (k in listOf(0,2)) assertEquals("整盘同行",after[57+k]-before[57+k],
            after[73+k]-before[73+k],.008f)
        val plateBehind=shot(1,388f)
        assertEquals(before[59],plateBehind[59],.0001f)
        assertEquals(.894f,before[58],.0001f)
    }

    @Test fun cameraFocusHandleCrashRescueDeliveryAndPeekAreIdenticalForEveryDish() {
        val master=BoardTiming(File("../tools/"+scene.sheet).readText(),scene)
        for (frame in 0..683) {
            val n=master.source(frame.toFloat())
            val p=shot(1,n)
            for (dish in 2..players.size) {
                assertArrayEquals("dish=$dish F$frame",p,shot(dish,n),0f)
                val ref=players[0]
                val test=players[dish-1]
                assertArrayEquals(ref.lens,test.lens,0f)
                assertArrayEquals(ref.track,test.track,0f)
                assertArrayEquals(ref.actor,test.actor,0f)
                assertArrayEquals(ref.plane,test.plane,0f)
                for (i in 0..2) {
                    assertArrayEquals(ref.viewMotion.rows[i],test.viewMotion.rows[i],0f)
                    assertArrayEquals(ref.objectMotion.rows[i],test.objectMotion.rows[i],0f)
                }
            }
        }
        val p=shot(1,461f)
        assertTrue(players[0].lens[0] in 1.5f..2.95f)
        assertEquals(1780f,p[12],.001f)
        assertEquals(.438371f,p[10],.0001f)
    }

    @Test fun liftAndTwoSlipsThenTheLidPeeks() {
        for(cut in 1..players.size){
            val contact=shot(cut,240f)
            val crack=shot(cut,248f)
            fun handle(p:FloatArray)=p[42]+1.205f*p[34]
            assertTrue("不是没碰过的盖子",handle(crack)>handle(contact)+.025f)
            assertTrue(top(shot(cut,317f))-top(shot(cut,323f))>75f)
            assertTrue(top(shot(cut,338f))-top(shot(cut,342f))>22f)
            assertTrue(top(shot(cut,374f))>=1600f)
            assertTrue(top(shot(cut,494f))>=1600f)
            assertTrue(top(shot(cut,524f)) in 1260f..1490f)
            assertTrue(top(shot(cut,542f))>=1600f)
        }
    }

    @Test fun scrubbingUsesAllThreeExposureSamplesInTheSameWorld() {
        for(cut in 1..players.size){
            val film=players[cut-1]
            for(n in listOf(22f,237f,246.2f,252f,288f,380f,402f,420f,452f,515f,530f,548f)){
                val once=shot(cut,n)
                val lens=film.lens.copyOf()
                val motion=film.viewMotion.rows.map { it.copyOf() }
                shot(cut,329f)
                val twice=shot(cut,n)
                assertArrayEquals("cut=$cut, n=$n",once.copyOf(13),twice.copyOf(13),.00001f)
                assertArrayEquals(lens,film.lens,.00001f)
                for(i in motion.indices)assertArrayEquals(motion[i],film.viewMotion.rows[i],.00001f)
                for(i in listOf(3,6,9)){
                    val length=sqrt((0..2).sumOf { k -> twice[i+k].toDouble()*twice[i+k] })
                    assertEquals(1.0,length,.002)
                }
                assertTrue(film.viewMotion.rows.all { r -> r.all { it.isFinite() } })
                assertTrue(film.objectMotion.rows.all { r -> r.all { it.isFinite() } })
            }
        }
    }
}
