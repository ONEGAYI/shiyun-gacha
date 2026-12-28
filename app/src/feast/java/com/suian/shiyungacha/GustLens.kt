package com.suian.shiyungacha

/** 每张底片只配一行摄影表。预先拆成不可变快照，界面和食器线程共用，丢帧时也不插值帘边。 */
internal class GustLens(data: ByteArray) {
    private val frames: Array<GustFrame>

    init {
        val rail = Rail(data, 0, 299, 6)
        val row = FloatArray(rail.stride)
        frames = Array(rail.count) { i ->
            rail.sample(i.toFloat(), row)
            GustFrame(i, row[0], row[1], row[2], row[3], row[4], row[5])
        }
    }

    fun at(index: Int): GustFrame = frames[index.coerceIn(0, frames.lastIndex)]
}

/** 画幅内归一化的盘心、盘径和帘下摆，Y 向下。 */
internal data class GustFrame(
    override val index: Int, val cx: Float, val cy: Float, val w: Float,
    val mid: Float, val slope: Float, val bend: Float
) : FilmFrame {
    override val visible get() = index >= 214

    override fun pose(height: Float): TrayPose {
        // painted.plate_cut 的碟沿椭圆是 936×566 / 941。按镜距 3.6 个盘径和
        // 青釉碟口沿高 .117 反投影，圈足低 .057 画幅盘径，局部单位宽 .969 盘径。
        val diameter = 360f * w
        val width = .969f * diameter
        val foot = (height - 640f) * .5f + 640f * cy + .057f * diameter
        return TrayPose(360f * cx, foot, width, 38.4f, 0f, 0f, 0f, 3.6f, 0f, 1f, 0f)
    }
}
