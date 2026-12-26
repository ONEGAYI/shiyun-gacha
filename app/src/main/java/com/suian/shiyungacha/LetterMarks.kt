package com.suian.shiyungacha

import java.nio.ByteBuffer
import java.nio.ByteOrder

/** V12 场景的矢量网格外沿，坐标单位为 720 × 1600 画幅的像素。 */
internal class LetterMarks(val frame:Int,val outlines:List<FloatArray>) {
    companion object {
        fun decode(bytes:ByteArray):List<LetterMarks> {
            val data=ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
            val marks=List(6) {
                val frame=data.short.toInt()
                val contours=List(data.short.toInt()) {
                    FloatArray(2*data.short.toInt()) { data.float }
                }
                LetterMarks(frame,contours)
            }
            require(!data.hasRemaining())
            return marks
        }
    }
}
