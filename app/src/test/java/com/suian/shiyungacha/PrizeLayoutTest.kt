package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class PrizeLayoutTest {
    @Test fun eachImpressionStrikesOnCueAndStopsForSkip() {
        for (cue in listOf(426, 432, 438, 444, 450, 456)) {
            assertEquals(0f, impression(0f, cue), 0f)
            assertEquals(0f, impression(cue - .1f, cue), 0f)
            assertTrue(impression(cue.toFloat(), cue) in .8f.. .97f)
            assertTrue(impression(cue + 3f, cue) > 1f)
            assertEquals(1f, impression(471f, cue), 0f)
            assertEquals(1f, impression(560f, cue), 0f)
        }
    }

    @Test fun titleKeepsClearOfStarsAndFood() {
        for (height in listOf(1280f, 1600f, 1680f)) {
            val layout = PrizeLayout(height)
            val starTop = layout.starY - 32f
            val starBottom = layout.starY + 58f
            assertTrue(starTop >= height * .10f)
            // 菜名回弹到最大时，下方仍留白，不占用原先的落款区域。
            val titleBottomLimit = height * .285f
            // 原字形和不同字体度量下的短菜名、两行 18 字菜名。
            for ((width, rows) in listOf(299f to 90f, 400f to 145f, 960f to 284f, 1800f to 145f)) {
                for (n in 456..471) {
                    val k = layout.fit(width, rows) * impression(n.toFloat(), 456)
                    assertTrue(width * k <= 660f)
                    assertTrue(layout.titleY - rows * k / 2 > starBottom)
                    assertTrue(layout.titleY + rows * k / 2 < titleBottomLimit)
                }
            }
            assertTrue(layout.fit(960f, 284f) > layout.fit(1800f, 145f))
            assertTrue(layout.fit(299f, 90f) >= 1.35f)
        }
    }
}
