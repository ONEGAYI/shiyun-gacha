package com.suian.shiyungacha

import java.io.IOException
import java.util.concurrent.Executor
import org.junit.Assert.*
import org.junit.Test

class SparrowPlaybackTest {
    @Test fun familyOnlyStartsOnAnActualBreakfastReveal() {
        assertTrue(playsSparrow(true, Meal.BREAKFAST, true))
        assertFalse(playsSparrow(true, Meal.BREAKFAST, false))
        assertFalse(playsSparrow(false, Meal.BREAKFAST, true))
        assertFalse(playsSparrow(true, Meal.LUNCH, true))
        assertFalse(playsSparrow(true, Meal.DINNER, true))
        val show=DeskShow(false, null, null, true)
        assertTrue(show.sparrow && show.playTrack && !show.noon)
        assertEquals(-10000f,show.elapsed(0),0f)
        assertEquals(213, SparrowClock.index(show.elapsed(7100)))
        assertEquals(238, SparrowClock.index(show.elapsed(7934)))
        assertEquals(299, SparrowClock.index(show.elapsed(10001)))
        val again=DeskShow(true, null, null, true)
        assertFalse(again.sparrow || again.playTrack)
        assertEquals(0f,again.elapsed(0),0f)
    }

    private class Pump: Executor {
        val jobs=ArrayDeque<Runnable>()
        override fun execute(command:Runnable){ jobs.add(command) }
        fun drain(){ while(jobs.isNotEmpty())jobs.removeFirst().run() }
    }

    @Test fun decodeIsBoundedAndDoesNotPlayTheBacklogOrConfuseFrameIndices(){
        val queue=Pump()
        val reads=mutableListOf<Int>()
        val strip=SceneStrip(queue,{ n->reads.add(n); "image$n" },{throw it})
        assertEquals("image0",strip.request(0).value)
        queue.drain()
        assertTrue(reads.size in 3..8)
        assertEquals("image1",strip.request(1).value)
        val old=strip.request(213)
        assertTrue(old.index<213)
        assertEquals("image"+old.index,old.value)
        assertEquals(1,queue.jobs.size)
        queue.drain()
        assertFalse(reads.any { it in 10..212 })
        assertEquals(213,strip.request(213).index)
        queue.drain()
        strip.request(299)
        queue.drain()
        assertEquals("image299",strip.request(299).value)
        assertTrue(reads.all { it<=299 })
        strip.close()
    }

    @Test fun skipCancelsPrefetchAndCorruptFrameFailsOnlyOnce(){
        val queue=Pump()
        var attempts=0
        var errors=0
        fun newStrip()=SceneStrip(queue,{ n->
            attempts++
            if(n>0)throw IOException("truncated")
            n
        },{ errors++ })
        val stopped=newStrip()
        stopped.request(0)
        stopped.close()
        queue.drain()
        assertEquals(1,attempts)
        assertEquals(0,errors)
        val broken=newStrip()
        broken.request(0)
        queue.drain()
        broken.request(12)
        queue.drain()
        assertEquals(1,errors)
    }

    @Test fun actualBackdropDrawsAreCountedOnceWithoutTheFinalHoldOrQuickRedraw(){
        val samples = SparrowSamples()
        assertTrue(samples.include(0))
        assertFalse(samples.include(0))
        assertTrue(samples.include(2))
        assertFalse(samples.include(2))
        assertEquals(3, samples.frames("skip"))
        assertEquals(300, samples.frames("complete"))
        assertTrue(samples.include(299))
        assertFalse(samples.include(299))
        assertEquals(300, samples.frames("skip"))

        val w = FrameWindow(30)
        w.frame(0, true, 12_000)
        w.frame(65_000_000, true, 26_000)
        val report = w.stats(7).record(135, Quality.BALANCED, 540, 960, "skip", 80,
            16384, 0, backgroundFrames = 3)
        assertTrue(report.contains("早雀") && report.contains("跳过"))
        assertTrue(report.contains("空景绘制 2/3"))
        assertTrue(report.contains("65.0 ms"))
        assertFalse(report.contains("纹理更新"))
        assertFalse(report.contains("提交 2/2"))
    }
}
