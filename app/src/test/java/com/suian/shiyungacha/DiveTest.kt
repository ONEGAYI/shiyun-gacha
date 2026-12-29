package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

/** 固定证据来自 V12/flight.json 和 Blender，不由安卓的烘焙脚本生成。 */
internal object Original {
    val generated = File(System.getProperty("shiyun.generated") ?: "build/generated/shiyun")
    val stage = File(generated, "assets/stage")
    val rows = File("src/test/resources/v12-camera.csv").readLines().drop(1).mapIndexed { frame,line ->
        line.split(',').map(String::toFloat).toFloatArray().also { require(it[0]==frame.toFloat()) }
    }
    fun compare(pose:FloatArray, n:Int) {
        val ref=rows[n]
        for (i in 0..12) {
            val epsilon=if (i==12) .002f else 2e-5f
            assertEquals("F$n 机位/三轴/像素焦距[$i]",ref[1+i],pose[i],epsilon)
        }
    }
}

@Category(BakedAssets::class)
class DiveTest {
    private val path = Rail(File(Original.stage,"rail.bin").readBytes())
    private fun frame(n:Int) = FloatArray(path.stride).also { path.sample(n.toFloat(),it) }

    @Test fun lockAllAerialCamerasAndTheMeteorInSensorSpace() {
        assertEquals(472,Original.rows.size)
        for (n in 0..240) {
            val p=frame(n)
            Original.compare(p,n)
            val v=Original.rows[n]
            assertEquals("F$n 星心X",v[17],p[16],.001f)
            assertEquals("F$n 星心Y",v[18],p[17],.001f)
            assertEquals("F$n 机位时钟",v[19],p[31],.001f)
        }
    }

    @Test fun keepTheOriginalHoldAndCatchupNotTheV125Reframe() {
        val hold = (109..191).filter { k ->
            val p=frame(k)
            fun axis(i:Int) = -p[0]*p[i] + (1.205f-p[1])*p[i+1] - p[2]*p[i+2]
            val f=p[12]/-axis(9)
            val x=360+f*axis(3)
            val y=800-f*axis(6)
            val pitch=Math.toDegrees(kotlin.math.asin(p[10].toDouble()))
            x in 250f..394f && y in 1030f..1155f && pitch in 36.0..47.0 && p[17]+255<y
        }
        assertEquals((114..173).toList(),hold)
        assertEquals(541.929f, frame(185)[17]-frame(204)[17],.003f)
        for (n in 115..239) {
            val a=frame(n)
            val b=frame(n+1)
            assertTrue("F$n 真实星高仍然下降", b[14]<a[14])
        }
    }

    @Test fun apertureFollowsTheSourceRatherThanAConstantScreenBlur() {
        val lens=Rail(File(Original.stage,"optics.bin").readBytes(),0,471,3)
        val p=FloatArray(3)
        for (n in 0..471) {
            lens.sample(n.toFloat(),p)
            val v=Original.rows[n]
            assertEquals("F$n 焦平面",v[14],p[0],.0002f)
            val diameter=v[13]*v[16]*.001f/(v[14]*v[15])
            assertEquals("F$n 远处弥散圆",diameter,p[1],.006f)
            assertTrue("F$n 曝光区间",p[2] in 0f..1f)
        }
        lens.sample(192f,p)
        assertTrue(p[2] in .18f.. .22f)
    }

    @Test fun theWakeComesFromFixedWorldPointsNotTheLens() {
        val data=java.nio.ByteBuffer.wrap(File(Original.stage,"drift.bin").readBytes())
            .order(java.nio.ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        assertEquals(305*4,data.remaining())
        for ((n,i,x,y) in listOf(
            listOf(136,215,698,660),listOf(185,235,432,126),listOf(204,27,468,693)
        )) {
            val pose=frame(n)
            fun axis(k:Int) = (0..2).sumOf { j ->
                ((data[i*4+j]-pose[j])*pose[k+j]).toDouble()
            }
            val d=-axis(9)
            assertTrue(d>.28)
            assertEquals(x.toDouble(),360+pose[12]*axis(3)/d,.6)
            assertEquals(y.toDouble(),800-pose[12]*axis(6)/d,.6)
        }
    }
}
