package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test

class AnimaticTest {
    private val cues = File("../tools/animatic/timing.csv").readText()
    private val clock = BoardTiming(cues)

    @Test fun beatsHaveSpaceAndShareOneClock() {
        assertEquals(0f, clock.source(-1f), 0f)
        assertEquals(clock.last + 1, clock.durationMs * 60 / 1000)
        assertTrue(clock.frame("dive") - clock.frame("island") >= 48)
        assertTrue(clock.frame("peek") - clock.frame("hold") >= 15)
        assertTrue(clock.last - clock.frame("hide") >= 10)
        for ((beat, n) in mapOf("sky" to 22, "handle" to 240, "glass" to 288, "land" to 402,
            "stars" to 426, "title" to 456, "peek" to 494, "hide" to 542)) {
            assertEquals(beat, n.toFloat(), clock.source(clock.frame(beat).toFloat()), 0f)
        }
        val samples = (0..clock.last*2).map { clock.source(it/2f) }
        assertTrue(samples.zipWithNext().all { (a,b) -> b > a && b-a < .8f })
        assertEquals(561f, clock.source(900f), 0f)
        assertThrows(IllegalArgumentException::class.java) { BoardTiming(cues+"\n1,562,cut") }
        assertThrows(IllegalArgumentException::class.java) { BoardTiming(cues+"\n650,562,peek") }
    }

    @Test fun springDownThenTiltUpThroughTheSteam() {
        assertEquals(Portico.AIM,FirstLight.aim(0f),.0001f)
        assertTrue(FirstLight.aim(5f) < Portico.AIM)
        assertTrue(FirstLight.aim(15f) > Portico.AIM + .5f)
        assertTrue(FirstLight.aim(20f) > Portico.Y)
        assertTrue((6..22).zipWithNext().all { (a,b) -> FirstLight.aim(b.toFloat()) >= FirstLight.aim(a.toFloat()) })
    }

    @Test fun exportsAndScrubsUseExactlyTheSameFrameNumbers() {
        assertEquals((0..clock.last).toList(), clock.selection("all"))
        assertEquals(listOf(0,7,32,clock.last), clock.selection("0,7,32,${clock.last}"))
        for (bad in listOf("../0","1,0","0,0","-1","1,2,999999","")) {
            assertThrows(IllegalArgumentException::class.java) { clock.selection(bad) }
        }
        val cue = clock.frame("handle")
        assertEquals(cue + 30,clock.advance(cue,500_000_000L))
        assertEquals(clock.last,clock.advance(cue,12_000_000_000L))
        assertEquals(cue,clock.advance(cue,-1L))
    }

    @Test fun theCameraAndMotionBlurDoNotCutOrDependOnSeekHistory() {
        val data = File(Original.generated.parentFile, "animatic/assets/animatic/board.bin").readBytes()
        val board = FilmSample(data) { File(Original.stage,it).readBytes() }
        val reference = Rail(data,0,284,47)
        val row = FloatArray(47)
        for (n in listOf(251.25f,251.5f,251.75f,178.4f,283.5f,239.8f,247f)) {
            reference.sample(n,row)
            board.at(n,true,true)
            for (i in 0..12) assertEquals("n=$n idx=$i",row[i],board.pose[i],1e-5f)
            assertArrayEquals(row.copyOfRange(40,44),board.shutterStar,1e-5f)
            assertArrayEquals(row.copyOfRange(44,47),board.lens,1e-5f)
            // n274 后摄影机已站定等盖撞上来，只有演员拖影，不能给远景凭空加速度。
            val moves=board.viewMotion.rows.any { r -> r.any { it != 0f } }
            assertEquals("camera n=$n",n<274f,moves)
            if (n>=274f) assertTrue(board.objectMotion.rows.any { r -> r.any { it != 0f } })
        }
        fun shot(n:Float): List<Float> {
            board.at(n,true,true)
            return board.pose.toList()+board.lens.toList()+board.actor.toList()+
                board.viewMotion.rows.flatMap { it.toList() }
        }
        val peek = shot(518f)
        // 片尾是近景小比例实物，速度包围要贴着真实几何体而不是套用原直径。
        val scale=kotlin.math.sqrt((33..35).sumOf { (board.pose[it]*board.pose[it]).toDouble() }).toFloat()
        assertTrue(scale in .10f.. .24f)
        assertEquals(scale*1.08f,board.actor[3],.0001f)
        assertEquals(scale*.212f,board.plane[3],.0001f)
        assertEquals(1.0,(0..2).sumOf { (board.plane[it]*board.plane[it]).toDouble() },.0001)
        assertTrue(board.objectMotion.rows.all { r -> r.all { it.isFinite() } })
        shot(442f)
        shot(140f)
        assertEquals(peek,shot(518f))
        assertTrue(shot(561f).all { it.isFinite() })
        assertEquals(0f,board.actor[3],0f)
    }
}
