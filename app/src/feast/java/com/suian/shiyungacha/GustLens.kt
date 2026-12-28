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
    val index: Int, val cx: Float, val cy: Float, val w: Float,
    val mid: Float, val slope: Float, val bend: Float
) {
    private companion object {
        const val PITCH = 38.4f
        const val DEPTH = 3.6f
        const val HANDOFF = 1200f
        const val CATCH_UP = 240f
    }

    fun carry(ms: Float, height: Float, seat: PlaceSettings.Seat, count: Int): TrayPose? {
        if (index < 214) return null
        // painted.plate_cut 的碟沿椭圆是 936×566 / 941。按镜距 3.6 个盘径和
        // 青釉碟口沿高 .117 反投影，圈足低 .057 画幅盘径，局部单位宽 .969 盘径。
        val diameter = 360f * w
        val width = .969f * diameter
        val foot = (height - 640f) * .5f + 640f * cy + .057f * diameter
        if (ms <= 0f) return TrayPose(360f * cx, foot, width, PITCH, 0f, 0f, 0f, DEPTH, 0f, 1f, 0f)

        // 只接手腕送远的后半程：早于 1080ms 的近镜会把高杯杯口再次放大到出画。
        // 最后 240ms 将取样速度从 0 匀加速到 1，交接时位置和速度都与原轨迹相同。
        val dt = (ms - (HANDOFF - CATCH_UP)).coerceAtLeast(0f)
        val time = if (ms >= HANDOFF) ms else HANDOFF - CATCH_UP * .5f + dt * dt / (2f * CATCH_UP)
        val hand = TableService.serve(time, 0, count, seat.x, seat.foot, seat.width, height)
        if (ms >= HANDOFF) return hand
        val grip = smooth(0f, HANDOFF, ms)
        val lift = hand.lift * smooth(0f, 520f, ms)
        fun mix(a: Float, b: Float) = a + (b - a) * grip
        return TrayPose(
            mix(360f * cx, hand.x), mix(foot, hand.y + hand.lift) - lift,
            mix(width, hand.width), mix(PITCH, hand.pitch),
            hand.yaw * grip, hand.roll * grip, hand.tip * grip, 1f / mix(1f / DEPTH, 1f / hand.depth),
            lift, 1f, 0f, hand.lagX * grip, hand.lagZ * grip
        )
    }
}
