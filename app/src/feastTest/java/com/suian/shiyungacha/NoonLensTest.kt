package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

class NoonLensTest {
    private val noon by lazy {
        NoonLens(File("build/generated/lunch-camera/assets/noon/camera.bin").readBytes())
    }
    private val dishes = listOf(DishCard.key("家常小炒"), "buns", "soy_milk", "shaomai")

    @Category(BakedAssets::class)
    @Test fun compactInscriptionFitsBelowSkipAndAboveTheTallCup() {
        // yogurt.tray 杯口最高处的实测顶点，按实际的整桌机位投到短屏画布。
        val camera = TrayGLCamera()
        for (h in listOf(594f, 620f, 640f, 675f)) {
            val title = NoonTitle(h)
            assertTrue(title.sealY - title.sealWidth / 8f >= 67f)
            assertTrue(title.nameY - 15f >= title.sealY + title.sealWidth / 8f + 3f)
            for (n in listOf(1, 2, 3, 4, 17)) for (t in 110..915 step 5) {
                val shot = Serving(null, List(n) { "yogurt" }, h, t.toFloat(), 0f, noon = noon)
                camera.set(shot.items.single().pose, h)
                val e = camera.eye
                val c = camera.clip
                fun q(i: Int) = -.2506f * e[i] + .65f * e[i+3] - .2287f * e[i+6]
                val y = h * .5f * (1f - (c[5]*q(1) + c[9]*q(2) + c[13]) / (c[15]-q(2)))
                assertTrue("$h: $n plates at $t ms, top $y", title.nameY + 16f <= y)
            }
        }
        for (h in listOf(744f, 800f, 878f)) {
            val title = NoonTitle(h)
            assertEquals(h * .30125f, title.nameY, 0f)
            assertEquals(h * .225f, title.sealY, 0f)
            assertEquals(220f, title.sealWidth, 0f)
        }
    }

    @Test fun stageHasOneClockAndThreeIndependentTracks() {
        assertEquals(9600f, NoonStage.REVEAL + TableService.span(1), .001f)
        assertEquals("noon/mix.ogg", NoonStage.sound(true, true))
        assertEquals("noon/effects.ogg", NoonStage.sound(false, true))
        assertEquals("noon/music.ogg", NoonStage.sound(true, false))
        assertNull(NoonStage.sound(false, false))
    }

    @Category(BakedAssets::class)
    @Test fun projectedMealIsRealAndHandOffIsContinuous() {
        for (h in listOf(675f, 800f, 878f)) for (n in listOf(1, 2, 3, 4, 17)) {
            val meal = List(n) { dishes[it % dishes.size] }
            fun shot(t: Float) = Serving(null, meal, h, t - NoonStage.REVEAL, 0f, noon = noon)
            assertTrue(shot(0f).items.isEmpty())
            assertTrue(shot(4730f).items.isEmpty())
            val first = shot(6850f).items.single()
            assertEquals(meal.first(), first.key)
            with(first.pose) {
                assertEquals(194.5f, x, .1f)
                assertEquals(516.4f * h / 800, y, .1f)
                assertEquals(183.06f, width, .05f)
                assertEquals(1f, sceneWeight, .0001f)
                assertEquals(0f, lift + land, .0001f)
            }
            var prev = first.pose
            for (ms in 6851..9160 step 5) {
                val q = shot(ms.toFloat()).items.single()
                assertEquals(first.key, q.key)
                val p = q.pose
                assertEquals(1f, p.opacity, 0f)
                assertTrue(abs(prev.x - p.x) < 4 && abs(prev.y - p.y) < 6)
                assertTrue(abs(prev.width - p.width) < 4 && p.depth > 1f)
                prev = p
            }
            val end = shot(NoonStage.REVEAL + TableService.span(n))
            val skipped = Serving(null, meal, h, null, end.scroll, noon = noon)
            assertEquals(skipped.items, end.items)
        }
    }

    @Category(BakedAssets::class)
    @Test fun highCupAndRimAgreeWithFilmCameraAtTheBrake() {
        // motion.rig('A',6.85) 投影的 16.8 cm 食器；实际 GL 矩阵含偏心项。
        val h = 675f
        val first = Serving(null, listOf("soy_milk"), h, 6850f-NoonStage.REVEAL, 0f, noon=noon)
        val camera = TrayGLCamera().apply { set(first.items.single().pose, h) }
        fun check(x: Float, y: Float, screenX: Float, screenY: Float) {
            val eye = camera.eye
            val clip = camera.clip
            val u = eye[0]*x + eye[3]*y
            val v = eye[1]*x + eye[4]*y
            val z = eye[2]*x + eye[5]*y
            val w = clip[11]*z + clip[15]
            assertEquals(screenX, 180f*(1f + (clip[0]*u + clip[8]*z + clip[12])/w), .01f)
            assertEquals(screenY, 400f*(1f - (clip[5]*v + clip[9]*z + clip[13])/w), .01f)
        }
        check(0f, .65f, 197.980f, 405.222f)
        check(.50f, .10f, 288.842f, 505.612f)
    }

    @Category(BakedAssets::class)
    @Test fun quickReplayAndSwapDoNotRevisitTheSpoon() {
        val fast = Serving(null, dishes, 800f, 0f, 0f)
        assertTrue(fast.items.isEmpty())
        val wall = Serving(null, dishes, 800f, null, 0f)
        val swapped = Serving(null, dishes, 800f, null, 0f, 0, "tea_egg", TableService.exchangeMs, noon)
        assertEquals(wall.items.toSet(), swapped.items.toSet())
    }
}
