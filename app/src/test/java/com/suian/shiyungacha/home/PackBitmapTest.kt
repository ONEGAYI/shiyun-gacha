package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Test
import java.awt.image.BufferedImage

class PackBitmapTest {
    @Test fun translucentWhiteKeepsOriginalRgbForTextureUploadButNotForCanvas() {
        // JVM 端用两种 ARGB 像素储存形式模拟 Android，检查原始通道，而非会反预乘的 getRGB。
        val decoder = PackBitmapDecoder { _: ByteArray, _: Int, premultiplied: Boolean ->
            val type = if (premultiplied) BufferedImage.TYPE_INT_ARGB_PRE else BufferedImage.TYPE_INT_ARGB
            val image = BufferedImage(1, 1, type)
            image.setRGB(0, 0, 0x40ffffff)
            (image.raster.getDataElements(0, 0, null) as IntArray).single()
        }
        val png = byteArrayOf()
        assertEquals(0x40ffffff, decoder.model(png, 512))
        assertEquals(0x40ffffff, decoder.model(png, 1024))
        assertEquals(0x40404040, decoder.canvas(png, 512))
    }
}
