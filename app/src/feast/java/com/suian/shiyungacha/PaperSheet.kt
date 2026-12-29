package com.suian.shiyungacha

import java.nio.ByteBuffer
import kotlin.math.ceil
import kotlin.math.floor
import kotlin.math.hypot

internal fun paperRimWidth(scale: Float) = maxOf(.8f, .20f*scale)

/** 对应 hinges.shot：齐次相机，4 壁、4 盖、匣底各四个 (x,y,深度)，画序，床高。 */
internal class PaperSheet(val values: FloatArray) {
    val bed get() = values[129]
    fun layer(i: Int) = values[120+i].toInt()
    fun x(face: Int, i: Int) = values[12 + face*12 + i*3]
    fun y(face: Int, i: Int) = values[13 + face*12 + i*3]
    fun depth(face: Int, i: Int) = values[14 + face*12 + i*3]

    init {
        require(values.all { it.isFinite() })
        var seen = 0
        for (i in 0..8) {
            val face = layer(i)
            require(face in 0..8 && values[120+i] == face.toFloat() && seen and (1 shl face) == 0)
            seen = seen or (1 shl face)
            for (j in 0..3) require(depth(face, j) > 0f)
        }
    }

    // 屏幕左上为原点，顺时针时靛背迎向观众，才遮住食器。
    fun back(n: Int) = (x(n,1)-x(n,0))*(y(n,2)-y(n,0)) > (y(n,1)-y(n,0))*(x(n,2)-x(n,0))

    fun edgeScale(n: Int) = hypot(x(n,1)-x(n,0), y(n,1)-y(n,0))/19.68f

    // 四角深度均为正，透视网格是投影四角的凸组合。连最粗的圆角描边和抗锯齿
    // 余量都在同一侧画外时，才可省去整张纸的投影、着色和提交。
    fun outside(n: Int, height: Float, scale: Float = edgeScale(n)): Boolean {
        var left = x(n,0)
        var right = left
        var low = y(n,0)
        var high = low
        for (i in 1..3) {
            val u = x(n,i)
            val v = y(n,i)
            left = minOf(left, u)
            right = maxOf(right, u)
            low = minOf(low, v)
            high = maxOf(high, v)
        }
        val pad = paperRimWidth(scale)*.5f + 2f
        val top = (FoldFrame.HEIGHT-height)*.5f - pad
        return right < -pad || left > FoldFrame.WIDTH+pad || high < top || low > FoldFrame.HEIGHT-top
    }
}

/** 开场准备一次，绝不改写交给 GL 的 direct buffer。翻过最后一张纸后共用全透遮罩。 */
internal class PaperCover {
    private val width = FoldFrame.WIDTH
    private val height = FoldFrame.HEIGHT
    private val pixels = ByteArray(width*height)
    private val bits = ShortArray(pixels.size)
    private val left = IntArray(height)
    private val right = IntArray(height)
    private val xs = FloatArray(6)
    private val ys = FloatArray(6)
    private val edges = FloatArray(6)
    private var clear: ByteBuffer? = null

    fun build(frame: Int, paper: PaperSheet): ByteBuffer? {
        if (frame !in 182..202) return null
        if (frame == 182) return ByteBuffer.allocateDirect(pixels.size).asReadOnlyBuffer()
        val standing = frame <= 189
        if (!standing && (0..7).none { paper.back(it) }) {
            clear?.let { return it }
            pixels.fill(-1)
            return snapshot().also { clear = it }
        }
        bits.fill(if (standing) 0 else -1)
        pixels.fill(if (standing) 0 else -1)
        left.fill(width)
        right.fill(0)
        if (standing) {
            // 竖壁内只能看见两扇内盖之间的开口，不能让高杯从匣外探出。
            val corners = intArrayOf(0,3,2, 3,2,1)
            for (i in corners.indices) {
                xs[i] = paper.x(4+i/3, corners[i])
                ys[i] = paper.y(4+i/3, corners[i])
            }
            stamp(6, true)
        }
        for (n in 0..7) {
            if (!paper.back(n)) continue
            for (i in 0..3) {
                xs[i] = paper.x(n,i)
                ys[i] = paper.y(n,i)
            }
            stamp(4, false)
            // 纸芯和铰链也在前景。沿四条边各向外挪 5/8 单位，等效原版 4× 下 5px 描边。
            for (i in 0..3) {
                val j = (i+1)%4
                val dx = paper.x(n,j) - paper.x(n,i)
                val dy = paper.y(n,j) - paper.y(n,i)
                val w = .625f / hypot(dx,dy)
                xs[0] = paper.x(n,i); ys[0] = paper.y(n,i)
                xs[1] = paper.x(n,j); ys[1] = paper.y(n,j)
                xs[2] = xs[1]+dy*w; ys[2] = ys[1]-dx*w
                xs[3] = xs[0]+dy*w; ys[3] = ys[0]-dx*w
                stamp(4, false)
            }
        }
        // 纸翼没扫到的位置仍是初始的全遮或全透，不用在整幅画面重算覆盖率。
        for (y in 0 until height) {
            val row = y*width
            for (i in row+left[y] until row+right[y]) {
                val samples = Integer.bitCount(bits[i].toInt() and 0xffff)
                pixels[i] = ((samples*255+8)/16).toByte()
            }
        }
        return snapshot()
    }

    private fun snapshot() = ByteBuffer.allocateDirect(pixels.size).apply {
        put(pixels)
        flip()
    }.asReadOnlyBuffer()

    // 每个像素 16 位，逐位保存 4×4 子样本。按扫描线填区间，重叠纸边不重复扣透明度。
    private fun stamp(n: Int, open: Boolean) {
        var low = ys[0]
        var high = low
        for (i in 1 until n) {
            low = minOf(low, ys[i])
            high = maxOf(high, ys[i])
        }
        val end = ceil(high*4).toInt().coerceAtMost(height*4)
        for (y in floor(low*4).toInt().coerceAtLeast(0) until end) {
            val v = (y+.5f)*.25f
            var count = 0
            for (i in 0 until n) {
                val j = (i+1)%n
                if ((ys[i]>v) == (ys[j]>v)) continue
                edges[count++] = xs[i] + (xs[j]-xs[i])*((v-ys[i])/(ys[j]-ys[i]))
            }
            java.util.Arrays.sort(edges, 0, count)
            val line = y/4
            val row = line*width
            val shift = (y%4)*4
            for (i in 0 until count step 2) {
                val l = (edges[i]*4+.5f).toInt().coerceAtLeast(0)
                val r = (edges[i+1]*4+.5f).toInt().coerceAtMost(width*4)
                if (l >= r) continue
                val from = l/4
                val limit = (r+3)/4
                left[line] = minOf(left[line], from)
                right[line] = maxOf(right[line], limit)
                for (x in from until limit) {
                    val a = maxOf(0, l-4*x)
                    val b = minOf(4, r-4*x)
                    val mask = ((1 shl b) - (1 shl a)) shl shift
                    val k = row+x
                    val old = bits[k].toInt()
                    bits[k] = (if (open) old or mask else old and mask.inv()).toShort()
                }
            }
        }
    }
}
