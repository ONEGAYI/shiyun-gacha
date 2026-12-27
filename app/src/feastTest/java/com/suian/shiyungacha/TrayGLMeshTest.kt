package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test

class TrayGLMeshTest {
    private fun triangle(texture: ByteArray) = ByteBuffer.allocate(16 + 3 * 56 + 12 + texture.size)
        .order(ByteOrder.LITTLE_ENDIAN).apply {
            put("TR01".toByteArray()).putInt(3).putInt(3).putInt(texture.size)
            for (x in listOf(-.5f, 0f, .5f)) {
                putFloat(x).putFloat(0f).putFloat(.1f)
                putFloat(0f).putFloat(1f).putFloat(0f)
                putFloat(.9f).putFloat(.7f).putFloat(.4f)
                putFloat(.24f).putFloat(.86f).putFloat(1f)
                putFloat(.25f).putFloat(.75f)
            }
            putInt(0).putInt(2).putInt(1).put(texture)
        }

    @Test fun littleEndianMeshKeepsFoodWeightsTextureOrientationAndIndexOrder() {
        val png = byteArrayOf(-119, 80, 78, 71)
        val bytes = triangle(png).array()
        val mesh = TrayGLMesh.read(bytes)
        assertEquals(168, mesh.vertices.remaining())
        val v = mesh.vertices.asFloatBuffer()
        assertEquals(-.5f, v[0], 0f)
        assertEquals(.24f, v[9], 0f)
        assertEquals(.86f, v[10], 0f)
        assertEquals(1f, v[11], 0f)
        assertEquals(.75f, v[13], 0f)
        assertEquals(.5f, v[28], 0f)
        assertEquals(3, mesh.indexCount)
        assertEquals(2, mesh.indices.getInt(4))
        assertArrayEquals(png, bytes.copyOfRange(mesh.textureOffset, bytes.size))
        val plain = triangle(byteArrayOf()).array()
        assertEquals(plain.size, TrayGLMesh.read(plain).textureOffset)
    }

    @Test fun invalidHeaderBoundsAndOutOfRangeIndicesNeverReachTheGpu() {
        fun malformed(offset: Int, value: Int) = triangle(byteArrayOf()).putInt(offset, value).array()
        for (bytes in listOf(
            ByteArray(12), malformed(0, 0), malformed(4, Int.MAX_VALUE),
            malformed(8, 2), malformed(12, 1), malformed(12, -1),
            malformed(184, -1), malformed(192, 3)
        )) {
            assertThrows(IllegalArgumentException::class.java) { TrayGLMesh.read(bytes) }
        }
    }
}
