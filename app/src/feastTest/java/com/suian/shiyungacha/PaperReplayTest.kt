package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class PaperReplayTest {
    @Test fun reuseOnlyTheCurrentShotAndViewportWhileTheDisplayListSurvives() {
        val replay = PaperReplay()
        val recorded = mutableListOf<Pair<Int, Float>>()
        fun draw(f: Int, height: Float = 800f, valid: Boolean = true) {
            replay.record(f, height, valid) { recorded += f to height }
        }
        draw(184)
        draw(184)
        draw(185)
        draw(184)
        draw(184, 800.25f)
        draw(184, 800.25f, valid = false)
        draw(184, 800.25f)
        draw(299)
        draw(299)
        assertEquals(listOf(184 to 800f, 185 to 800f, 184 to 800f, 184 to 800.25f,
            184 to 800.25f, 299 to 800f), recorded)
    }
}
