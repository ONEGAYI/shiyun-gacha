package com.suian.shiyungacha

/** 早、晚餐实时景与盘底共用同一时刻的快照。先随相机，再连着同一只盘子送到餐位。 */
internal sealed interface FilmFrame {
    val index: Int
    val visible: Boolean
    fun pose(height: Float): TrayPose
}

private const val HANDOFF = 1200f
private const val CATCH_UP = 240f

internal fun FilmFrame.carry(ms: Float, height: Float, seat: PlaceSettings.Seat, count: Int): TrayPose? {
    if (!visible) return null
    val start = pose(height)
    if (ms <= 0f) return start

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
        mix(start.x, hand.x), mix(start.y, hand.y + hand.lift) - lift,
        mix(start.width, hand.width), mix(start.pitch, hand.pitch),
        mix(start.yaw, hand.yaw), mix(start.roll, hand.roll), mix(start.tip, hand.tip),
        1f / mix(1f / start.depth, 1f / hand.depth), lift, 1f, 0f,
        hand.lagX * grip, hand.lagZ * grip, start.sceneWeight * (1f - grip), start.sceneHeight
    )
}
