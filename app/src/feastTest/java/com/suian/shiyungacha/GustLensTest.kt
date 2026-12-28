package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.*
import org.junit.Assert.*
import org.junit.Test

class GustLensTest {
    private val card = DishCard.key("breakfast.42", "米酒汤圆", "photo.jpg")
    private val meal = listOf(card, "buns", "tea_egg", "soy_milk")

    // painted.framing(t) 与 paint_veil.EDGE 的实测行；不要求旧审片构建生成早餐底片。
    private fun rail() = ByteBuffer.allocate(300 * 24).order(ByteOrder.LITTLE_ENDIAN).apply {
        fun put(index: Int, vararg row: Float) = row.forEachIndexed { i, v -> putFloat(index * 24 + i * 4, v) }
        put(213, .505487f, .563787f, .747855f, 2f, 0f, 0f)
        put(214, .505487f, .563787f, .747855f, 1.064423f, .140423f, .004259f)
        put(228, .504415f, .560924f, .777115f, .476f, .430f, .013f)
        put(238, .503575f, .558681f, .800044f, -1f, 0f, 0f)
        put(299, .500001f, .549131f, .897642f, -1f, 0f, 0f)
    }

    @Test fun oneImmutableCameraAndHemSamplePerImage() {
        val lens = GustLens(rail().array())
        val reveal = lens.at(228)
        assertEquals(2f, lens.at(213).mid, 0f)
        assertEquals(-1f, lens.at(238).mid, 0f)
        assertEquals(299, lens.at(300).index)
        assertEquals(0, lens.at(-1).index)
        assertEquals(GustFrame(228, .504415f, .560924f, .777115f, .476f, .430f, .013f), reveal)
        assertEquals(reveal, lens.at(228))
        assertThrows(IllegalArgumentException::class.java) { GustLens(ByteArray(299 * 24)) }
        assertThrows(IllegalArgumentException::class.java) { GustLens(rail().putFloat(32, Float.NaN).array()) }
    }

    @Test fun onlyTheFirstRealDishAppearsBehindTheCurtainAndOnlyWhileOpening() {
        val lens = GustLens(rail().array())
        for (wall in listOf(meal, meal.reversed())) {
            fun at(index: Int, ms: Float?) = Serving(null, wall, 800f, ms, 0f, film = lens.at(index))
            assertTrue(at(0, -10000f).items.isEmpty())
            assertTrue(at(213, -2900f).items.isEmpty())
            for (index in listOf(214, 228, 238, 299)) {
                val item = at(index, (index - 300) / .03f).items.single()
                assertEquals(wall.first(), item.key)
                assertEquals(1f, item.pose.opacity, 0f)
                assertEquals(0f, item.pose.lift + item.pose.land, 0f)
            }
            // 即使保留了旧的摄影快照，跳过、恢复、换菜也不能重回帘后；直接重抽仍走原来的端盘。
            val table = Serving(null, wall, 800f, null, 0f)
            assertEquals(table.places, at(0, null).places)
            assertEquals(table.items, at(299, TableService.span(wall.size)).items)
            val swap = Serving(null, wall, 800f, null, 0f, 0, "wontons", 300f)
            assertEquals(swap.items, Serving(null, wall, 800f, null, 0f, 0, "wontons", 300f,
                film = lens.at(228)).items)
            assertTrue(Serving(null, wall, 800f, 0f, 0f).items.isEmpty())
        }
    }

    private fun TrayGLCamera.project(x: Float, y: Float, z: Float, h: Float): Pair<Float, Float> {
        fun q(i: Int) = eye[i]*x + eye[i+3]*y + eye[i+6]*z
        fun c(i: Int) = clip[i]*q(0) + clip[i+4]*q(1) + clip[i+8]*q(2) + clip[i+12]
        return (1f + c(0)/c(3))*180f to (1f - c(1)/c(3))*h*.5f
    }

    @Test fun actualCardRimFollowsThePaintedEllipseWithoutStretchingOnTallOrShortScreens() {
        val mesh = DishCardMesh.build().vertices.asFloatBuffer()
        val lens = GustLens(rail().array())
        for (height in listOf(594f, 640f, 800f, 878f)) for (frame in listOf(228, 299)) {
            val shot = Serving(null, meal, height, (frame - 300) / .03f, 0f, film = lens.at(frame))
            val pose = shot.items.single().pose
            val camera = TrayGLCamera().apply { set(pose, height) }
            val rim = (0 until mesh.limit() step TrayGLMesh.STRIDE / 4).filter { mesh[it+1] == .111f }
                .map { j -> camera.project(mesh[j], mesh[j+1], mesh[j+2], height) }
            // painted.py: 圆碟在 941 宽的图层上占 936×566。量的是盘沿外接椭圆，并非圈足。
            val left = rim.minOf { it.first }
            val top = rim.minOf { it.second }
            val right = rim.maxOf { it.first }
            val bottom = rim.maxOf { it.second }
            assertEquals(if (frame == 228) 181.59f else 180f, (left+right)*.5f, .5f)
            val cy = if (frame == 228) 358.99f else 351.44f
            assertEquals(cy + (height-640f)*.5f, (top+bottom)*.5f, 2f)
            val w = if (frame == 228) 279.76f else 323.15f
            assertEquals(w * 936/941, right-left, 1f)
            assertEquals(w * 566/941, bottom-top, 1f)
        }
    }

    @Test fun highCupDoesNotGrowOrLeaveTheFrameWhenTheWristTurns() {
        // 酸奶杯实模的杯口高 .440 个盘径。只检查盘底宽度会漏掉近侧透视放大。
        val camera = TrayGLCamera()
        val last = GustLens(rail().array()).at(299)
        val wall = listOf("yogurt", card)
        var width = 360f
        for (ms in 0..1900 step 10) {
            val p = Serving(null, wall, 594f, ms.toFloat(), 0f, film = last).items.single().pose
            camera.set(p, 594f)
            val xs = (0 until 120).map {
                val a = it * PI / 60
                camera.project(.5f*cos(a).toFloat(), .44f, .5f*sin(a).toFloat(), 594f).first
            }
            val current = xs.max() - xs.min()
            if (ms <= 1200) {
                assertTrue("杯口在 $ms ms 推近：$width -> $current", current <= width + .01f)
            } else {
                // 接手后沿用原来的转腕和刹停，透视变化必须和普通端盘逐帧相同。
                assertEquals(Serving(null, wall, 594f, ms.toFloat(), 0f).items.single().pose, p)
            }
            assertTrue("杯口在 $ms ms 出画", xs.min() > 0f && xs.max() < 360f)
            width = current
        }
    }

    @Test fun liftingDoesNotReplayTheEntranceOrZoomInAgainBeforeTheNormalDelivery() {
        val end = GustLens(rail().array()).at(299)
        for (h in listOf(594f, 800f, 878f)) for (n in listOf(1, 2, 3, 4, 17)) {
            val wall = List(n) { meal[it % meal.size] }
            fun at(t: Float) = Serving(null, wall, h, t, 0f, film = end)
            var prev = at(-1f).items.single().pose
            assertEquals(prev, at(0f).items.single().pose)
            assertTrue(at(700f).items.single().pose.lift > 25f)
            for (ms in 5..1900 step 5) {
                val p = at(ms.toFloat()).items.single().pose
                assertEquals(1f, p.opacity, 0f)
                assertTrue(hypot(p.x-prev.x, p.y-prev.y) < 6f)
                assertTrue(abs(p.pitch-prev.pitch) < .6f && abs(p.yaw-prev.yaw) < .5f)
                assertTrue("首盘宽度突变或二次推近：$ms $prev -> $p", p.width in (prev.width-4f)..(prev.width+.001f))
                prev = p
            }
            for (ms in listOf(1200f, 1900f, 2100f, TableService.span(n))) {
                assertEquals(Serving(null, wall, h, ms, 0f).places, at(ms).places)
            }
        }
    }

    @Test fun glHemUsesTheImageMarginsAndTheCurrentSnapshotEvenWhenThePlateIsStationary() {
        val lens = GustLens(rail().array())
        val items = Serving(null, meal, 800f, -2400f, 0f, film = lens.at(228)).items
        val shot = TrayGLFrame(items, 800f, 0f, 800f, film = lens.at(228))
        val frames = TrayGLFrames()
        assertTrue(frames.offer(shot))
        val hem = FloatArray(4)
        frames.take().glHem(720, 1600, hem)
        fun edge(x: Float): Float {
            val u = hem[0] * x - .5f
            return hem[1] + hem[2] * u + hem[3] * sin(6.2831853f * u)
        }
        // F228 画幅内的下摆高度分别为 .3555、.476、.5965。GL 从屏幕底边向上量。
        assertEquals(984.96f, edge(180f), .01f)
        assertEquals(830.72f, edge(360f), .01f)
        assertEquals(676.48f, edge(540f), .01f)
        shot.copy(viewHeight = 594f).glHem(540, 891, hem)
        assertEquals(468.54f, edge(270f), .01f)

        for (next in listOf(lens.at(238), null)) {
            assertTrue(frames.offer(shot.copy(film = next)))
            frames.take().glHem(720, 1600, hem)
            assertEquals(0f, hem[0], 0f)
            shot.glHem(720, 1600, hem)
        }
    }

    @Test fun skippingWhileDrawingDoesNotPresentTheMaskedCloseUpOnTheWall() {
        val lens = GustLens(rail().array())
        val frames = TrayGLFrames()
        fun closeUp(f: Int): TrayGLFrame {
            val row = lens.at(f)
            val shot = Serving(null, meal, 800f, (f-300)/.03f, 0f, film = row)
            return TrayGLFrame(shot.items, 800f, 0f, 800f, film = row)
        }
        frames.offer(closeUp(228))
        val drawing = frames.take()
        frames.offer(closeUp(238))
        assertTrue(frames.mayPresent(drawing))
        val wall = Serving(null, meal, 800f, null, 0f)
        frames.offer(TrayGLFrame(wall.items, 800f, wall.layout.head, 800f-wall.layout.tail))
        assertFalse(frames.mayPresent(drawing))
        assertTrue(frames.mayPresent(frames.take()))
    }
}
