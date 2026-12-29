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
}
