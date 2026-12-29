package com.suian.shiyungacha

import java.io.DataInputStream
import java.io.InputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 茶室机位的 1/8 像素投影。只在加载时还原；播放、跳转都按绝对帧号直接寻址。 */
internal class NoonGrid(source: InputStream) {
    val cols: Int
    val rows: Int
    val keys: IntArray
    private val offsets: IntArray
    private val points: ShortArray
    val stride: Int

    init {
        val input = DataInputStream(source)
        require(input.readInt() == 0x4e524d31) { "room.bin 格式不符，需 NRM1" }
        fun intLE() = Integer.reverseBytes(input.readInt())
        cols = intLE()
        rows = intLE()
        val count = intLE()
        require(cols > 0 && rows > 0 && count in 2..576)
        keys = IntArray(count) { intLE() }
        require(keys.first() >= 0 && keys.last() < 576 &&
            (1 until count).all { keys[it] > keys[it - 1] })

        val rowSize = (cols + 1) * 2
        stride = rowSize * (rows + 1)
        offsets = IntArray(count)
        var frames = 0
        for (i in keys.indices) {
            val start = keys[maxOf(0, i - 1)]
            val end = keys[minOf(i + 1, keys.lastIndex)]
            offsets[i] = frames - start
            frames += end - start + 1
        }
        points = ShortArray(frames * stride)
        // 不保留第二份整表。每次只读一帧，先还原竖向差，再加同机位的上一帧。
        val buffer = ByteArray(stride * 2)
        val values = ByteBuffer.wrap(buffer).order(ByteOrder.LITTLE_ENDIAN).asShortBuffer()
        var pos = 0
        for (i in keys.indices) {
            val start = keys[maxOf(0, i - 1)]
            val end = keys[minOf(i + 1, keys.lastIndex)]
            for (frame in start..end) {
                input.readFully(buffer)
                values.rewind()
                values.get(points, pos, stride)
                for (j in pos + rowSize until pos + stride) {
                    points[j] = (points[j] + points[j - rowSize]).toShort()
                }
                if (frame > start) {
                    for (j in pos until pos + stride) {
                        points[j] = (points[j] + points[j - stride]).toShort()
                    }
                }
                pos += stride
            }
        }
        require(input.read() == -1) { "room.bin 存在多余坐标" }
    }

    fun sample(view: Int, frame: Float, out: FloatArray) {
        val first = frame.toInt()
        val k = frame - first
        val a = (offsets[view] + first) * stride
        val b = if (k == 0f) a else a + stride
        for (j in out.indices) {
            val v = points[a + j].toFloat()
            out[j] = (v + (points[b + j] - v) * k) * .125f
        }
    }
}
