package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class DishCardMeshTest {
    private val mesh = DishCardMesh.build()
    private val data = mesh.vertices.asFloatBuffer()
    private val stride = TrayGLMesh.STRIDE / 4
    private val vertices = (0 until data.remaining() step stride).map { i ->
        FloatArray(stride) { data[i + it] }
    }

    @Test fun plateAndSignShareOneRigidMeshWithAContactFootAndOutwardNormals() {
        assertTrue(vertices.all { it[0] in -0.5f..0.5f && it[1] in 0f..0.65f && it[2] in -0.5f..0.5f })
        assertTrue(vertices.all { it[11] == 0f }) // 惯性不能把签从碟上挪开。
        assertEquals(1f, vertices.maxOf { it[0] } - vertices.minOf { it[0] }, .001f)
        val foot = vertices.filter { it[1] == 0f }
        assertTrue(foot.any { it[0] < -.1f } && foot.any { it[0] > .1f })
        val ids = mesh.indices.asIntBuffer()
        for (i in 0 until mesh.indexCount step 3) {
            val a = vertices[ids[i]]
            val b = vertices[ids[i + 1]]
            val c = vertices[ids[i + 2]]
            // 每个面的绕序与法线一致，避免片元着色器把亮面当成背光。
            var dot = 0f
            for (axis in 0..2) {
                val j = (axis + 1) % 3
                val k = (axis + 2) % 3
                dot += a[3 + axis] * ((b[j] - a[j]) * (c[k] - a[k]) - (b[k] - a[k]) * (c[j] - a[j]))
            }
            assertTrue("triangle ${i / 3}", dot > 0f)
        }
    }

    @Test fun letteringStaysUprightAndBroadThroughServingAndBothSidesOfAnExchange() {
        val face = vertices.filter { it[12] >= 0f }
        fun at(u: Float, v: Float) = face.first { it[12] == u && it[13] == v }
        val camera = TrayGLCamera()
        val seat = PlaceSettings(6, 640f).seat(0, 0f)
        val (x, y, width) = seat
        val poses = listOf(
            TableService.serve(1000f, 0, 6, x, y, width, 640f),
            TableService.serve(TableService.span(6), 0, 6, x, y, width, 640f),
            TableService.exchange(220f, true, x, y, width, 640f),
            TableService.exchange(1000f, false, x, y, width, 640f),
        )
        for (pose in poses) {
            camera.set(pose, 640f)
            fun project(p: FloatArray, axis: Int): Float {
                val e = camera.eye
                fun q(i: Int) = p[0] * e[i] + p[1] * e[i + 3] + p[2] * e[i + 6]
                return q(axis) * pose.depth / (pose.depth - q(2))
            }
            for (edge in listOf(0f, 1f)) {
                assertTrue(project(at(1f, edge), 0) - project(at(0f, edge), 0) > .62f)
                assertTrue(project(at(edge, 0f), 1) - project(at(edge, 1f), 1) > .30f)
            }
        }
    }
}
