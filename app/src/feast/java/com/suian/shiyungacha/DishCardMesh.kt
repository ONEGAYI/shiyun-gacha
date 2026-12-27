package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin

/** 一盘一签。圈足在 Y=0；签脚落在平底碟心，字面朝 +Z，后仰约 30 度。 */
internal object DishCardMesh {
    private const val SECTORS = 96
    private const val FLOOR = .064f
    private const val HALF_WIDTH = .36f
    private const val HALF_DEPTH = .164f
    private const val IVORY = 0xfff4dc
    private const val JADE = 0x216064
    private const val GOLD = 0xeab458
    private const val LACQUER = 0x9b3021

    // 由底向外翻到碟心。angle 是法线从 +Y 向外的角度，描金口内侧绕两圈青弦纹。
    private class Ring(val r: Float, val y: Float, val angle: Int, val color: Int = IVORY)
    private val profile = arrayOf(
        Ring(0f, .023f, 180), Ring(.183f, .023f, 180),
        Ring(.198f, 0f, 180), Ring(.218f, 0f, 140), Ring(.227f, .024f, 123),
        Ring(.353f, .037f, 164), Ring(.425f, .054f, 158),
        Ring(.470f, .078f, 142), Ring(.497f, .103f, 120),
        Ring(.500f, .111f, 90, GOLD), Ring(.497f, .117f, 45, GOLD),
        Ring(.491f, .120f, 0), Ring(.485f, .119f, -20),
        Ring(.481f, .117f, -28, JADE), Ring(.470f, .110f, -38, JADE),
        Ring(.467f, .108f, -38), Ring(.459f, .102f, -38),
        Ring(.456f, .100f, -38, JADE), Ring(.453f, .097f, -38),
        Ring(.423f, .075f, -30), Ring(.397f, FLOOR, 0),
    ) + (19 downTo 0).map { Ring(it * .02f, FLOOR, 0) }

    // 朱漆折签的截面。两翼有厚度，侧面开口，两端描金。
    private class Edge(val y: Float, val z: Float, val color: Int)
    private val fold = arrayOf(
        Edge(FLOOR, HALF_DEPTH, 0xffffff), Edge(.376f, -.016f, GOLD),
        Edge(.376f, -.034f, LACQUER), Edge(FLOOR, -HALF_DEPTH, LACQUER),
        Edge(FLOOR, -.139f, LACQUER), Edge(.353f, -.024f, LACQUER),
        Edge(FLOOR, .139f, LACQUER),
    )

    fun build(): TrayGLMesh {
        fun buffer(size: Int) = ByteBuffer.allocateDirect(size).order(ByteOrder.nativeOrder())
        val vertices = buffer((profile.size * SECTORS + fold.size * 6) * TrayGLMesh.STRIDE)
        val indices = buffer(((profile.size - 2) * SECTORS + fold.size + 5) * 6 * 4)
        fun vertex(
            x: Float, y: Float, z: Float, nx: Float, ny: Float, nz: Float,
            color: Int, rough: Float, ao: Float, u: Float = -1f, v: Float = -1f
        ) {
            vertices.putFloat(x).putFloat(y).putFloat(z)
            vertices.putFloat(nx).putFloat(ny).putFloat(nz)
            vertices.putFloat((color shr 16) / 255f)
                .putFloat((color shr 8 and 255) / 255f).putFloat((color and 255) / 255f)
            vertices.putFloat(rough).putFloat(ao).putFloat(0f).putFloat(u).putFloat(v)
        }
        fun triangle(a: Int, b: Int, c: Int) { indices.putInt(a).putInt(b).putInt(c) }

        for ((i, ring) in profile.withIndex()) {
            val angle = ring.angle * PI / 180
            val radial = sin(angle).toFloat()
            val ny = cos(angle).toFloat()
            for (j in 0 until SECTORS) {
                val t = 2 * PI * j / SECTORS
                val c = cos(t).toFloat()
                val s = sin(t).toFloat()
                val x = ring.r * c
                val z = ring.r * s
                // 两条签脚附近的瓷面收暗。随盘一起端起，桌面投影另由 footprint 绘制。
                val ao = if (ring.y != FLOOR) 1f else {
                    val edge = maxOf(abs(x) - HALF_WIDTH, abs(z) - HALF_DEPTH)
                    .52f + .48f * ((edge + .01f) / .084f).coerceIn(0f, 1f)
                }
                vertex(x, ring.y, z, c * radial, ny, s * radial, ring.color, .23f, ao)
                if (i == 0) continue
                val a = (i - 1) * SECTORS + j
                val b = (i - 1) * SECTORS + (j + 1) % SECTORS
                if (profile[i - 1].r != 0f) triangle(a, a + SECTORS, b)
                if (ring.r != 0f) triangle(b, a + SECTORS, b + SECTORS)
            }
        }
        for ((i, a) in fold.withIndex()) {
            val b = fold[(i + 1) % fold.size]
            val length = hypot(b.y - a.y, b.z - a.z)
            val ny = (a.z - b.z) / length
            val nz = (b.y - a.y) / length
            val start = vertices.position() / TrayGLMesh.STRIDE
            fun corner(p: Edge, x: Float, u: Float, v: Float) {
                if (i == 0) vertex(x, p.y, p.z, 0f, ny, nz, a.color, .82f, 1f, u, v)
                else vertex(x, p.y, p.z, 0f, ny, nz, a.color, .28f, if (i >= 3) .58f else 1f)
            }
            corner(a, -HALF_WIDTH, 0f, 1f)
            corner(a, HALF_WIDTH, 1f, 1f)
            corner(b, HALF_WIDTH, 1f, 0f)
            corner(b, -HALF_WIDTH, 0f, 0f)
            triangle(start, start + 1, start + 2)
            triangle(start, start + 2, start + 3)
        }
        for (side in intArrayOf(-1, 1)) {
            val start = vertices.position() / TrayGLMesh.STRIDE
            for (p in fold) vertex(side * HALF_WIDTH, p.y, p.z, side.toFloat(), 0f, 0f, GOLD, .31f, 1f)
            fun cap(a: Int, b: Int, c: Int) {
                if (side < 0) triangle(start + a, start + b, start + c)
                else triangle(start + a, start + c, start + b)
            }
            cap(0, 1, 6)
            cap(1, 5, 6)
            cap(1, 2, 5)
            cap(2, 3, 4)
            cap(2, 4, 5)
        }
        vertices.flip()
        indices.flip()
        return TrayGLMesh(vertices, indices)
    }
}
