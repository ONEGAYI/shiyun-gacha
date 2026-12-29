package com.suian.shiyungacha

import java.io.EOFException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import org.junit.Assert.*
import org.junit.Test

class NoonGridTest {
    // 两个 1×1 视角、各两帧。差值先沿竖直方向、再沿时间累加，换视角重新起算。
    private val encoded = ByteBuffer.allocate(24 + 4 * 16).order(ByteOrder.LITTLE_ENDIAN).apply {
        put("NRM1".toByteArray())
        for (v in listOf(1, 1, 2, 258, 259)) putInt(v)
        fun grid(vararg row: Int) { for (x in row) putShort(x.toShort()) }
        grid(8, -8, 24, 0, 2, 32, -8, 32)
        grid(4, 2, 0, 8, -2, 6, 4, 0)
        grid(32767, -32768, 8, 0, 1, -1, 8, 16)
        grid(1, -1, 8, 4, 0, 0, 0, 0)
    }.array()

    @Test fun randomAccessPreservesFractionalProjectionAndWrapsPerView() {
        val track = NoonGrid(encoded.inputStream())
        assertArrayEquals(intArrayOf(258, 259), track.keys)
        val out = FloatArray(8)
        track.sample(1, 259f, out)
        assertArrayEquals(floatArrayOf(-4096f, 4095.875f, 2f, .5f, -4095.875f, 4095.75f, 3f, 2.5f), out, 0f)
        track.sample(0, 258.5f, out)
        assertArrayEquals(floatArrayOf(1.25f, -.875f, 3f, .5f, 1.375f, 3.5f, 2.25f, 4.5f), out, 0f)
        track.sample(0, 259f, out)
        assertEquals(1.5f, out[4], 0f)
        track.sample(1, 258f, out)
        assertEquals(4095.875f, out[0], 0f)
        assertEquals(-4096f, out[4], 0f)
    }

    @Test fun rejectsWrongFormatAndBrokenBoundaries() {
        fun reject(bytes: ByteArray) {
            assertThrows(IllegalArgumentException::class.java) { NoonGrid(bytes.inputStream()) }
        }
        reject(encoded.clone().apply { this[0] = 0 })
        reject(encoded.clone().apply { this[20] = this[16] })
        reject(encoded + byteArrayOf(0))
        assertThrows(EOFException::class.java) { NoonGrid(encoded.inputStream(0, encoded.size - 1)) }
    }
}
