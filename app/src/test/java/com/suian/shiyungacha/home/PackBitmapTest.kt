package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Test

class PackBitmapTest {
    @Test fun translucentWhiteKeepsOriginalRgbForTextureUploadButNotForCanvas() {
        // 只验证参数透传和预乘对原始 ARGB 的影响；输入是一颗已知像素，不在 JVM 解码 PNG。
        val pixel = byteArrayOf(64, -1, -1, -1)
        val calls = mutableListOf<Pair<Int, Boolean>>()
        val decoder = PackBitmapDecoder { data: ByteArray, edge: Int, premultiplied: Boolean ->
            assertSame(pixel, data)
            calls += edge to premultiplied
            val alpha = data[0].toInt() and 255
            fun channel(index: Int): Int {
                val color = data[index].toInt() and 255
                return if (premultiplied) (color * alpha + 127) / 255 else color
            }
            (alpha shl 24) or (channel(1) shl 16) or (channel(2) shl 8) or channel(3)
        }
        assertEquals(0x40ffffff, decoder.model(pixel, 512))
        assertEquals(0x40ffffff, decoder.model(pixel, 1024))
        assertEquals(0x40404040, decoder.canvas(pixel, 512))
        assertEquals(listOf(512 to false, 1024 to false, 512 to true), calls)
    }
}
