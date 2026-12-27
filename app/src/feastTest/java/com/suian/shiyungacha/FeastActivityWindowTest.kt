package com.suian.shiyungacha

import androidx.core.graphics.Insets
import org.junit.Assert.*
import org.junit.Test

class FeastActivityWindowTest {
    @Test fun openingAndDecisionTargetsFitBetweenCutoutAndBothKindsOfNavigation() {
        // 首装取景 720 × 1600；窄屏 320 × 600。系统栏与刘海、下沿手势区域只取并集。
        for ((width, height) in listOf(720 to 1600, 320 to 600)) {
            val scale = if (width == 720) 2 else 1
            for (nav in listOf(16, 48)) {
                val padding = deskPadding(
                    Insets.of(0, 24 * scale, 0, nav * scale),
                    Insets.of(0, 32 * scale, 0, 0),
                    Insets.of(0, 0, 0, 20 * scale)
                )
                assertEquals(32 * scale, padding.top)
                assertEquals((if (nav == 48) 48 else 20) * scale, padding.bottom)
                val unit = (width - padding.left - padding.right) / 360f
                val h = (height - padding.top - padding.bottom) / unit
                assertTrue(padding.top + (48f - 27f) * unit >= 32 * scale)
                assertTrue(padding.top + (h - 62f + 27f) * unit <= height - nav * scale)
                val layout = PlaceSettings(7, h)
                assertTrue(layout.seat(6, layout.limit).caption + 42f <= h - layout.tail)
            }
        }
    }

    @Test fun firstFamilyShowNeverRequestsImmersiveButScreeningKeepsItsExactFlags() {
        assertNull(deskFullscreenFlags(integrated = true))
        assertEquals(5894, deskFullscreenFlags(integrated = false))
    }
}
