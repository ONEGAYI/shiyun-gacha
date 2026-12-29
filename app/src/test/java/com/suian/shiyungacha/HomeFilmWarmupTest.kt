package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class HomeFilmWarmupTest {
    @Test fun familyHomeNeverOpensTheOldProjectorOrSound() {
        val home = HomeFilmWarmup(localDraw = false)
        for (idle in listOf(0L, 340_000_001L, 20_000_000_000L))
            home.idle(idle, { error("不能读取笼屉电影") }, { error("不能预热旧音轨") })
        var loaded = false
        assertThrows(IllegalStateException::class.java) { home.prepare { loaded = true } }
        assertFalse(loaded)
    }

    @Test fun oldHomeCanWarmIncrementallyOrStartBeforeWarmupEnds() {
        val home = HomeFilmWarmup(localDraw = true)
        var steps = 0
        var sound = 0
        for (idle in listOf(340_000_000L, 350_000_000L, 400_000_000L, 500_000_000L))
            home.idle(idle, { ++steps == 2 }, { sound++ })
        assertEquals(2, steps)
        assertEquals(1, sound)
        assertTrue(home.prepare { error("无需再次准备") })

        val early = HomeFilmWarmup(localDraw = true)
        assertFalse(early.prepare { steps++ })
        early.idle(600_000_000L, { error("无需预热") }, { error("不补开播放器") })
        assertTrue(early.prepare { error("下一拍直接放映") })
        assertEquals(3, steps)
    }
}
