package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** filigree.paths 的短刀线。每帧命令长短不同，首次开席建索引，跳拍直接按电影帧取。 */
internal class PaperCuts(data: ByteArray) {
    private val stream = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
    private val offsets = IntArray(FamilyScene.FOLD.frames+1)
    private var end = 0
    val xy = FloatArray(72*2)
    var style = 0
        private set
    var light = 0
        private set
    var count = 0
        private set

    init {
        for (f in 0 until offsets.lastIndex) {
            require(stream.remaining() >= 2)
            offsets[f] = stream.position()
            val size = stream.short.toInt()
            require(size > 0)
            var previous = -1
            repeat(size) {
                require(stream.remaining() >= 3)
                val tag = stream.get().toInt()
                stream.get()
                val n = stream.get().toInt()
                require(tag in 0..11 && n in 2..72 && (tag in 2..9 || n == 4) && stream.remaining() >= n*4)
                if (tag == 10) require(previous == 7)
                if (tag == 11) require(previous == 3 || previous == 4)
                stream.position(stream.position()+n*4)
                previous = tag
            }
        }
        offsets[offsets.lastIndex] = stream.position()
        require(!stream.hasRemaining())
    }

    fun seek(frame: Int) {
        stream.position(offsets[frame]+2)
        end = offsets[frame+1]
    }

    fun next(): Boolean {
        if (stream.position() >= end) return false
        style = stream.get().toInt()
        light = stream.get().toInt() and 255
        count = stream.get().toInt()
        for (i in 0 until 2*count) xy[i] = stream.short/32f
        return true
    }
}
