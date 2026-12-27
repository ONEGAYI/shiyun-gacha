package com.suian.shiyungacha

/** 一匙载舟 A。与空景同时采样；杯、碗、手写签的原点都是托盘内的同一圈足。 */
internal class NoonLens(data: ByteArray) {
    private val rail = Rail(data, 258, 575, 7)
    private val foot = FloatArray(7)

    fun carry(ms: Float, height: Float, hand: TrayPose): TrayPose {
        val clock = ms + NoonStage.REVEAL
        if (clock < 4850f || ms >= 1000f) return hand
        rail.sample(clock * .06f, foot)
        // 先从右上方出焦，跟托盘刹住。匙和托盘留在桌上，只端走首道菜。
        val grip = smooth(40f, 1000f, ms)
        val lift = hand.lift * smooth(165f, 815f, ms)
        fun mix(a: Float, b: Float) = a + (b - a) * grip
        return TrayPose(
            mix(foot[0], hand.x), mix(foot[1] * height / 800f, hand.y + hand.lift) - lift,
            mix(foot[2], hand.width), mix(foot[3], hand.pitch), mix(foot[4], hand.yaw),
            mix(foot[5], hand.roll), hand.tip * grip, mix(foot[6], hand.depth),
            lift, smooth(4850f, 5060f, clock), 0f, hand.lagX * grip, hand.lagZ * grip, 1f - grip
        )
    }
}
