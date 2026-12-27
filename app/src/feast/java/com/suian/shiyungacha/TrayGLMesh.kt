package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** TR01 的两个视图与 PNG 共享一次资源读取；上传到 GPU 后不保留 CPU 副本。 */
internal class TrayGLMesh private constructor(
    val vertices: ByteBuffer, val indices: ByteBuffer, val textureOffset: Int
) {
    val indexCount = indices.remaining() / 4

    companion object {
        const val STRIDE = 14 * 4
        fun read(bytes: ByteArray): TrayGLMesh {
            fun slice(start: Int, size: Int) = ByteBuffer.wrap(bytes, start, size)
                .slice().order(ByteOrder.LITTLE_ENDIAN)
            require(bytes.size >= 16 && String(bytes, 0, 4, Charsets.US_ASCII) == "TR01") { "TR01 文件头错误" }
            val header = slice(0, 16)
            val n = header.getInt(4)
            val m = header.getInt(8)
            val png = header.getInt(12)
            require(n >= 3 && m > 0 && m % 3 == 0 && png >= 0 &&
                16L + n.toLong() * STRIDE + m * 4L + png == bytes.size.toLong()) { "TR01 长度错误" }
            val vertices = slice(16, n * STRIDE)
            val indices = slice(16 + n * STRIDE, m * 4)
            val ids = indices.asIntBuffer()
            for (i in 0 until m) require(ids[i] in 0 until n) { "TR01 索引越界：$i" }
            return TrayGLMesh(vertices, indices, bytes.size - png)
        }
    }
}
