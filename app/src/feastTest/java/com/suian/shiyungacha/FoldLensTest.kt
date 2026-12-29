package com.suian.shiyungacha

import java.io.ByteArrayInputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.*
import org.junit.Test

class FoldLensTest {
    // 来自 tools/fold/score.py 摄影机与 18.66 cm 口沿。单测不依赖离线空景或曾经的晚餐。
    private val rail = ByteBuffer.allocate(300 * 40).order(ByteOrder.LITTLE_ENDIAN).apply {
        fun row(frame: Int, vararg values: Float) {
            position(frame * 40)
            values.forEach { putFloat(it) }
        }
        row(181, 179.89647f, 360.2594f, 150.17874f, 48.49748f, -11.39752f, 0f, 0f, 3.30444f, 0f, 0f)
        row(182, 179.94118f, 359.66635f, 147.44339f, 49.28819f, -10.16522f, 0f, 0f, 3.34386f, 0f, 1f)
        row(194, 180.61025f, 340.57825f, 120.84435f, 55.72280f, 2.90585f, 0f, 0f, 3.82697f, 0f, 1f)
        row(202, 180.34633f, 327.82953f, 117.08746f, 55.78490f, 11.86589f, 0f, 0f, 3.77596f, 0f, 1f)
        row(203, 180.21913f, 330.25598f, 117.16573f, 55f, 13f, 0f, 0f, 3.75536f, 0f, 1f)
        row(221, 186.30771f, 360.18521f, 212.38474f, 26f, 25.47883f, 0f, 0f, 2.26005f, 66.57708f, 1f)
        row(239, 180f, 394.19852f, 250.40720f, 19.76358f, 25.22793f, 0f, 0f, 2.18720f, 0f, 1f)
        row(242, 180f, 382.50803f, 255.70474f, 20.58125f, 25.06875f, 0f, 0f, 2.16583f, 3.9203f, 1f)
        row(299, 180f, 382.69699f, 270.75180f, 35f, 5f, 0f, 0f, 2.10525f, 0f, 1f)
    }.array()
    // score.page 的真实前翼和两扇内盖；其余面朝上、对遮挡无贡献。
    private val sheets = ByteBuffer.allocate(300 * 130 * 4).order(ByteOrder.LITTLE_ENDIAN).apply {
        fun page(f: Int, n: Int, vararg xy: Float) {
            position((130*f + 12 + n*12)*4)
            for (i in 0..3) {
                putFloat(xy[i*2])
                putFloat(xy[i*2+1])
                putFloat(50f)
            }
        }
        for (f in 0..299) {
            for (n in 0..8) page(f, n, 0f,0f, 0f,1f, 1f,1f, 1f,0f)
            for (n in 0..8) putFloat(n.toFloat())
        }
        page(185,4, 66.80f,355.39f, 139.59f,245.19f, 205.01f,247.67f, 140.74f,367.91f)
        page(185,5, 280.99f,284.65f, 233.64f,413.88f, 149.57f,370.94f, 212.45f,249.69f)
        page(185,6, 232.84f,412.99f, 65.96f,354.54f, 136.32f,325.40f, 143.44f,327.69f)
        page(189,4, 78.04f,356.34f, 135.27f,246.21f, 162.65f,204.80f, 102.54f,322.97f)
        page(189,5, 271.00f,277.20f, 237.94f,400.91f, 203.33f,349.42f, 246.41f,222.34f)
        page(189,6, 236.91f,400.36f, 77.86f,356.03f, 147.33f,328.17f, 154.09f,329.93f)
        page(194,6, 237.44f,407.74f, 84.24f,377.56f, 145.59f,380.29f, 152.26f,381.59f)
    }.array()
    private val lens by lazy { FoldLens(rail, ByteArrayInputStream(sheets)) }
    private val card = DishCard.key("dinner.42", "番茄炒蛋", "photo.jpg")
    private val wall = listOf(card, "buns", "soy_milk")

    @Test fun theMaskScratchAreaNeverLeaksAcrossClosedSlitAndClearFrames() {
        val cover = PaperCover()
        val last = lens.at(202)
        val clear = cover.build(last.index, last.sheet)!!
        for (f in listOf(182, 189, 194, 185, 202, 182)) {
            val shot = lens.at(f)
            val rebuilt = cover.build(f, shot.sheet)!!
            assertTrue("F$f", shot.cover == rebuilt)
            assertTrue("全透快照被改写", last.cover == clear)
        }
    }

    @Test fun useTheActualSheetForBothPlateAndShadowThenClearItOnSkip() {
        val stride = 360 * 640
        assertNull(lens.at(181).cover)
        assertNull(lens.at(203).cover)
        fun pixel(i: Int, x: Int, y: Int) = lens.at(i).cover!![360*y+x].toInt() and 255
        assertEquals(listOf(0,255,0), listOf(140,171,210).map { pixel(185,it,320) })
        assertEquals(255, pixel(189,180,322))
        assertEquals(0, pixel(189,154,350))
        assertEquals(0, pixel(189,225,305))
        assertEquals(255, pixel(194,154,350))
        assertEquals(255, pixel(194,225,305))
        assertTrue((140..210).any { pixel(185,it,320) in 1..254 })
        val queued = TrayGLFrames()
        val uv = FloatArray(3)
        for (i in listOf(182, 185, 189, 194, 202)) {
            val row = lens.at(i)
            val items = Serving(null, wall, 800f, -3500f, 0f, film = row).items
            val frame = TrayGLFrame(items, 800f, 0f, 800f, film = row)
            val cover = checkNotNull(frame.paper)
            assertTrue(cover.isDirect)
            assertEquals(stride, cover.remaining())
            assertSame(cover, lens.at(i).cover)
            assertTrue(cover.isReadOnly)
            assertEquals(if (i in listOf(182,185)) 0 else 255, cover[320*360 + 180].toInt() and 255)
            // 720×1600 画面，顶底各多 160px；源遮罩左上为原点，GL 左下为原点。
            frame.glPaper(720, 1600, uv)
            assertEquals(.5f, uv[0] * 360, .0001f)
            assertEquals(0f, uv[2] - uv[1] * 1440, .0001f)
            assertEquals(1f, uv[2] - uv[1] * 160, .0001f)
            frame.copy(viewHeight = 594f).glPaper(540, 891, uv)
            assertEquals(23f/640, uv[2] - uv[1] * 891, .0001f)
            assertTrue(queued.offer(frame))
            val drawing = queued.take()
            val skip = frame.copy(film = null)
            assertTrue(queued.offer(skip))
            assertFalse(queued.mayPresent(drawing))
            queued.take().glPaper(720, 1600, uv)
            assertArrayEquals(FloatArray(3), uv, 0f)
        }
        assertThrows(java.io.EOFException::class.java) {
            FoldLens(rail, ByteArrayInputStream(sheets, 0, sheets.size - 1))
        }
        assertThrows(IllegalArgumentException::class.java) {
            FoldLens(rail.copyOf(299 * 40), ByteArrayInputStream(sheets))
        }
        assertThrows(IllegalArgumentException::class.java) {
            FoldLens(rail, ByteArrayInputStream(sheets + 0.toByte()))
        }
    }

    @Test fun oneContinuousCarryThenTheUsualWallSwapAndSkip() {
        for (height in listOf(594f, 878f)) for (n in listOf(1, 2, 3, 17)) {
            val meal = List(n) { wall[it % wall.size] }
            fun shot(t: Float?) = Serving(null, meal, height, t, 0f, film = lens.at(299))
            var prev = shot(-1f).items.single().pose
            assertEquals(prev, shot(0f).items.single().pose)
            for (ms in 5..1200 step 5) {
                val item = shot(ms.toFloat()).items.single()
                assertEquals(card, item.key)
                val p = item.pose
                assertEquals(1f, p.opacity, 0f)
                assertTrue(kotlin.math.hypot(p.x-prev.x, p.y-prev.y) < 6f)
                assertTrue(kotlin.math.abs(p.width-prev.width) < 4f)
                assertTrue(p.sceneWeight <= prev.sceneWeight)
                prev = p
            }
            for (ms in listOf(1200f, 1900f, TableService.span(n), null)) {
                assertEquals(Serving(null, meal, height, ms, 0f).places, shot(ms).places)
            }
            val swap = Serving(null, meal, height, null, 0f, 0, "tea_egg", 300f)
            assertEquals(swap.items, Serving(null, meal, height, null, 0f,
                0, "tea_egg", 300f, film = lens.at(194)).items)
        }
    }

    @Test fun changingScreenHeightOnlyMovesTheOrigamiAndThePlateTogether() {
        // 独立真值：score.camera(f).project() 投影 18.66 cm 食器上两点，不能用 360×800 拉伸。
        for (height in listOf(594f, 640f, 800f, 878f)) {
            val camera = TrayGLCamera()
            fun check(f: Int, x: Float, y: Float, u: Float, v: Float) {
                val shot = Serving(null, wall, height, (f-300)/.03f, 0f, film = lens.at(f))
                camera.set(shot.items.single().pose, height)
                val e = camera.eye
                val c = camera.clip
                fun q(i: Int) = e[i]*x + e[i+3]*y
                fun p(i: Int) = c[i]*q(0) + c[i+4]*q(1) + c[i+8]*q(2) + c[i+12]
                assertEquals(u, (1f + p(0)/p(3))*180f, .01f)
                assertEquals(v + (height-640f)/2, (1f - p(1)/p(3))*height/2, .01f)
            }
            check(194, .5f, .111f, 242.214f, 330.709f)
            check(221, 0f, .65f, 187.218f, 224.004f)
            check(221, .5f, .111f, 276.026f, 319.033f)
            check(239, .5f, .111f, 285.405f, 347.915f)
            check(299, .5f, .44f, 330.333f, 273.564f)
        }
    }

    @Test fun onlyTheDrawnPlateFollowsTheBoxAndDoesNotLandTwice() {
        for (meal in listOf(wall, wall.reversed())) {
            fun at(f: Int) = Serving(null, meal, 800f, (f-300)/.03f, 0f, film = lens.at(f))
            assertTrue(at(181).items.isEmpty())
            val strikes = Touchdowns()
            for (f in listOf(182, 194, 202, 203, 221, 239, 242, 299)) {
                val shot = at(f)
                val item = shot.items.single()
                assertEquals(meal.first(), item.key)
                assertEquals(1f, item.pose.opacity, 0f)
                assertFalse(shot.places.any(strikes::strike))
            }
            fun lift(f: Int) = at(f).items.single().pose.lift
            assertEquals(0f, lift(203), .001f)
            assertEquals(66.577f, lift(221), .001f)
            assertEquals(0f, lift(239), .001f)
            assertEquals(3.920f, lift(242), .001f)
            assertEquals(0f, lift(299), .001f)
        }
    }
}
