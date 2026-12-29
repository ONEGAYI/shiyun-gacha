package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class PaperMeshTest {
    // F185：内盖只开了一条缝，最近的尖角压在缝上。真值直接取 score.page.at 的纸面中点，
    // 不是四个投影角点的平均数。窗外和桌面来自 score.camera 的世界坐标投影。
    private val row = FloatArray(130).apply {
        for (i in 0..8) {
            this[120+i] = i.toFloat()
            for (j in 0..3) this[14+i*12+j*3] = 50f
        }
        floatArrayOf(408.08284f,284.24982f,-140.47929f,13767.73639f,
            66.04174f,-165.28265f,-552.61571f,31358.30052f,
            -.2319886f,.5805979f,-.7804405f,76.4354156f).copyInto(this)
        floatArrayOf(232.84141f,412.98771f,49.93002f, 65.96329f,354.53869f,54.49556f,
            136.31731f,325.39514f,44.64018f, 143.43597f,327.68645f,44.47315f)
            .copyInto(this, 12+6*12)
    }

    @Test fun tipAndRoomShareThePlateCameraAtBothMeshDensities() {
        val shot = PaperSheet(row)
        assertTrue(shot.back(6))
        for (n in listOf(6,12)) {
            val mesh = PaperMesh(n,n)
            fun center(x: Float, y: Float) {
                val mid = n*(n+2)
                assertEquals(x, mesh.xy[mid], .001f)
                assertEquals(y, mesh.xy[mid+1], .001f)
            }
            mesh.leaf(shot, 6)
            center(143.045f, 356.725f)
            mesh.plane(shot, -111f,41f,80f,222f,88f,true)
            center(282.279f, 64.975f)
            mesh.plane(shot, -86f,36f,0f,172f,90f,false)
            assertEquals(246.574f, mesh.xy[n], .001f)
            assertEquals(261.033f, mesh.xy[n+1], .001f)
        }
    }

    @Test fun rejectBrokenPanelsBeforeDrawingTheFirstFrame() {
        for ((j, v) in listOf(50 to Float.NaN, 14 to 0f, 123 to 2f)) {
            assertThrows(IllegalArgumentException::class.java) { PaperSheet(row.copyOf().apply { this[j] = v }) }
        }
    }

    @Test fun everyRoomVertexMatchesThePointCameraEvenAcrossTheNearPlane() {
        val shot = PaperSheet(row)
        val point = FloatArray(2)
        for (mesh in listOf(PaperMesh(54,26), PaperMesh(32,16))) {
            var behind = 0
            for (vertical in listOf(true, false)) {
                mesh.plane(shot, -150f,41f,80f,300f,88f,vertical)
                var k = 0
                for (j in 0..mesh.rows) for (i in 0..mesh.columns) {
                    val v = 88f*j/mesh.rows
                    val d = PaperMesh.project(row, -150f+300f*i/mesh.columns,
                        if (vertical) 41f else 41f-v, if (vertical) 80f-v else 80f, point, 0)
                    if (d < 8f) behind++
                    assertEquals(point[0], mesh.xy[k++], 0f)
                    assertEquals(point[1], mesh.xy[k++], 0f)
                }
            }
            assertTrue(behind in 1 until mesh.xy.size)
        }
    }

    @Test fun cullOnlyIfTheWholeWingIncludingItsRimMissesTheExtendedView() {
        fun wing(left: Float, top: Float, right: Float, bottom: Float) = PaperSheet(row.copyOf().apply {
            floatArrayOf(left,top,50f, right,top,60f, right,bottom,65f, left,bottom,55f).copyInto(this, 12)
        })
        // 360×800 的纸景上沿在 -80；短屏仍按中心裁切，不能按 0..640 判断。
        val high = wing(10f,-75f, 150f,-60f)
        assertFalse(high.outside(0, 800f))
        assertTrue(high.outside(0, 594f))
        val low = wing(50f,730f, 330f,750f)
        assertTrue(low.outside(0, 800f))
        assertFalse(low.outside(0, 878f))
        assertTrue(wing(400f,80f, 510f,95f).outside(0, 800f))
        assertTrue(wing(-160f,80f, -90f,95f).outside(0, 800f))
        // 四角都在画外、纸面仍穿过画幅；纸芯中心线出框，粗描边仍擦进画幅。
        assertFalse(wing(-100f,20f, 460f,200f).outside(0, 800f))
        assertFalse(wing(364f,100f, 1350f,130f).outside(0, 800f))
    }
}
