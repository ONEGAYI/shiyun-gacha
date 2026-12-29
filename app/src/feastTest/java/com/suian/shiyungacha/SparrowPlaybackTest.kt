package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.*
import org.junit.Test

class SparrowPlaybackTest {
    @Test fun familyOnlyStartsOnAnActualBreakfastReveal() {
        val sparrow = checkNotNull(familyScene(true, Meal.BREAKFAST, true))
        assertEquals(FamilyScene.SPARROW, sparrow)
        assertNull(familyScene(true, Meal.BREAKFAST, false))
        assertNull(familyScene(false, Meal.BREAKFAST, true))
        assertNotEquals(sparrow, familyScene(true, Meal.LUNCH, true))
        assertNotEquals(sparrow, familyScene(true, Meal.DINNER, true))
        val show=DeskShow(false, null, sparrow)
        assertTrue(show.scene == sparrow && show.playTrack)
        assertEquals(-10000f,show.elapsed(0),0f)
        assertEquals(213, sparrow.index(show.elapsed(7100)))
        assertEquals(238, sparrow.index(show.elapsed(7934)))
        assertEquals(299, sparrow.index(show.elapsed(10001)))
        val again=DeskShow(true, null, sparrow)
        assertFalse(again.scene != null || again.playTrack)
        assertEquals(0f,again.elapsed(0),0f)
    }

    // 一片可重复定位的原画，揭帘处多一块绢。网格首行故意不写下摆高度，
    // 它和 GL 裁切必须取同一份摄影表，而不是各自按一个近似时钟重采样。
    private fun rig(): ByteArray {
        val data = ByteBuffer.allocate(16000).order(ByteOrder.LITTLE_ENDIAN)
        data.put("SG26".toByteArray()).putShort(300).putShort(2)
        data.put(4).put("room".toByteArray()).put(4).put("veil".toByteArray())
        fun layer(part: Int, x: Float, mesh: Boolean) {
            data.put(part.toByte()).put(-1).put(if (mesh) 4 else 0)
            data.put(if (mesh) 4 else 0).put(if (mesh) 1 else 0).put(0)
            floatArrayOf(1f,0f,x, 0f,1f,0f, 0f,0f,1f).forEach { data.putFloat(it) }
        }
        repeat(300) { i ->
            data.putShort(if (i == 228) 2 else 1)
            layer(0, i.toFloat(), false)
            if (i == 228) {
                layer(1, 0f, true)
                repeat(10) { data.putShort((it % 5 * 180 * 8).toShort()).putShort(0) }
            }
        }
        return data.array().copyOf(data.position())
    }

    @Test fun seekingDrawsOnlyTheRequestedPartsAndReturnsTheMatchingHem() {
        val rail = ByteBuffer.allocate(300 * 24).order(ByteOrder.LITTLE_ENDIAN)
        rail.position(228 * 24)
        rail.asFloatBuffer().put(floatArrayOf(.504415f, .560924f, .777115f, .476f, .43f, .013f))
        val scene = SparrowRig(rail.array(), rig())
        val poses = mutableListOf<Int>()
        var reveals = 0
        for (frame in listOf(0,213,228,299,228)) {
            val shown = scene.draw(frame) { layer ->
                if (scene.parts[layer.part] == "room") poses.add(layer.matrix[2].toInt())
                else {
                    assertEquals(228, frame)
                    assertEquals(455.04f, layer.vertices[3], .001f)
                    assertEquals(609.28f, layer.vertices[5], .001f)
                    assertEquals(763.52f, layer.vertices[7], .001f)
                    reveals++
                }
            }
            assertEquals(frame, shown.index)
            if (frame == 228) assertEquals(.777115f, shown.w, 0f)
        }
        assertEquals(listOf(0,213,228,299,228), poses)
        assertEquals(2, reveals)
    }

    @Test fun badPartsAndTruncatedMotionFailBeforePlaybackWithoutBackgroundReads() {
        val data = rig()
        val rail = ByteArray(300 * 24)
        assertThrows(IllegalArgumentException::class.java) { SparrowRig(rail, data.copyOf(data.size-1)) }
        assertThrows(IllegalArgumentException::class.java) { SparrowRig(rail, data.copyOf(data.size+1)) }
        data[20] = 3 // 第一镜引用了不存在的部件。
        assertThrows(IllegalArgumentException::class.java) { SparrowRig(rail, data) }
    }

    @Test fun actualBackdropDrawsAreCountedOnceWithoutTheFinalHoldOrQuickRedraw(){
        val samples = SceneSamples(FamilyScene.SPARROW)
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
