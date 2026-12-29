package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.sin

private const val GRID_REF = 32
private const val LIGHT_REF = 64

/**
 * tools/gust/live.py 的逐层动作谱。开场校验一次、记下每拍起点，跳拍不用补放。
 * 矩阵投影单位方形；有网格时投影其局部坐标。所有距离均以原片 720×1280 为准。
 */
internal class SparrowRig(rail: ByteArray, data: ByteArray) {
    private val lens = GustLens(rail)
    private val stream = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
    private val shared = stream.duplicate().order(ByteOrder.LITTLE_ENDIAN)
    private class Block(val start: Int, val cols: Int, val rows: Int, val type: Int)
    private val blocks = ArrayList<Block>()
    private val offsets = IntArray(300)
    val parts: Array<String>
    private val layer: Layer

    private fun byte() = stream.get().toInt() and 255
    private fun reference() = stream.short.toInt() and 65535

    // SG26：原数据按出现次序编号。共享块只占两字节，随机回看不必从前一拍重建。
    private fun indexBlock(header: Layer, type: Int, bytes: Int) {
        if (header.flags and type != 0) {
            require(stream.remaining() >= 2)
            val block = requireNotNull(blocks.getOrNull(reference()))
            require(block.type == type && block.cols == header.cols && block.rows == header.rows)
        } else {
            require(bytes <= stream.remaining())
            blocks.add(Block(stream.position(), header.cols, header.rows, type))
            stream.position(stream.position() + bytes)
        }
    }

    private fun source(type: Int): ByteBuffer {
        if (layer.flags and type == 0) return stream
        shared.position(blocks[reference()].start)
        return shared
    }

    /** 只在 draw 回调内使用。网格、顶点明度与窗外片段的裁切线各复用一块工作区。 */
    class Layer(points: Int, clipPoints: Int) {
        val matrix = FloatArray(9)
        val vertices = FloatArray(points * 2)
        val colors = IntArray(points)
        val clip = FloatArray(clipPoints * 2)
        var part = 0
        var alpha = 255
        var flags = 0
        var cols = 0
        var rows = 0
        var clipPoints = 0
        val recessed get() = flags and 1 != 0
        val lit get() = flags and 2 != 0
        val hem get() = flags and 4 != 0
        val above get() = flags and 8 != 0
        val below get() = flags and 16 != 0
        val points get() = if (cols == 0) 0 else (cols + 1) * (rows + 1)
    }

    init {
        require(stream.remaining() >= 8 && stream.int == 0x36324753) // SG26
        require(stream.short.toInt() == offsets.size)
        val count = stream.short.toInt()
        require(count in 1..255)
        val name = Regex("[a-z][a-z0-9_]*")
        parts = Array(count) {
            require(stream.hasRemaining())
            val length = byte()
            require(length in 1..stream.remaining())
            String(ByteArray(length).also { stream.get(it) }, Charsets.US_ASCII).also { require(name.matches(it)) }
        }
        var points = 0
        var clip = 0
        val header = Layer(0, 0)
        for (i in offsets.indices) {
            offsets[i] = stream.position()
            require(stream.remaining() >= 2)
            val layers = stream.short.toInt()
            require(layers > 0)
            repeat(layers) {
                require(stream.remaining() >= 42)
                readHeader(header)
                require(header.part in parts.indices && header.flags < 128 && header.matrix.all { it.isFinite() })
                require((header.cols == 0) == (header.rows == 0))
                require(header.points > 0 || (!header.lit && header.flags and GRID_REF == 0))
                require(header.lit || header.flags and LIGHT_REF == 0)
                require(!header.hem || (i in 214..237 && header.rows > 0))
                points = maxOf(points, header.points)
                clip = maxOf(clip, header.clipPoints)
                if (header.points > 0) indexBlock(header, GRID_REF, header.points * 4)
                if (header.lit) indexBlock(header, LIGHT_REF, header.points)
                val bytes = header.clipPoints * 4
                require(bytes <= stream.remaining())
                stream.position(stream.position() + bytes)
            }
        }
        require(!stream.hasRemaining())
        layer = Layer(points, clip)
    }

    private fun readHeader(out: Layer) {
        out.part = byte()
        out.alpha = byte()
        out.flags = byte()
        out.cols = byte()
        out.rows = byte()
        out.clipPoints = byte()
        for (i in out.matrix.indices) out.matrix[i] = stream.float
    }

    private fun readPoints(input: ByteBuffer, out: FloatArray, count: Int) {
        for (i in 0 until count * 2) out[i] = input.short * .125f
    }

    fun draw(index: Int, paint: (Layer) -> Unit): GustFrame {
        val frame = lens.at(index)
        stream.position(offsets[frame.index])
        repeat(stream.short.toInt()) {
            readHeader(layer)
            val points = layer.points
            if (points > 0) readPoints(source(GRID_REF), layer.vertices, points)
            if (layer.hem) {
                // 帘底一排不用定点近似。与 TrayGLFrame.glHem 共用这一拍的三项系数。
                for (j in 0..layer.cols) {
                    val u = layer.vertices[j * 2] / 720f - .5f
                    layer.vertices[j * 2 + 1] =
                        1280f * (frame.mid + frame.slope * u + frame.bend * sin(6.2831853f * u))
                }
            }
            if (layer.lit) {
                val input = source(LIGHT_REF)
                for (j in 0 until points) layer.colors[j] = -0x1000000 or ((input.get().toInt() and 255) * 0x010101)
            }
            readPoints(stream, layer.clip, layer.clipPoints)
            paint(layer)
        }
        return frame
    }
}
