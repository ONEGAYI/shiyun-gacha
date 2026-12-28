package com.suian.shiyungacha

import kotlin.math.cos
import kotlin.math.sin

/** 盘底为各自的局部光轴。+Z 向观众，+Y 向上，翻到屏幕时只在这里处理一次 Y。 */
internal class TrayGLCamera {
    val eye = FloatArray(9)
    val plane = FloatArray(9)
    val clip = FloatArray(16)

    fun set(p: TrayPose, height: Float) {
        // 两列稍有侧视差。同一机位的桌面只跟随盘子转向，不跟随它倾覆。
        val local = 1f - p.sceneWeight
        val side = ((p.x - 180f) / 18f).coerceIn(-12f, 12f) * local
        eye.fill(0f)
        eye[0] = 1f
        eye[4] = 1f
        eye[8] = 1f
        turn(eye, 0, p.pitch)
        turn(eye, 1, side)
        eye.copyInto(plane)
        turn(plane, 1, p.yaw)
        turn(eye, 2, p.roll)
        turn(eye, 0, p.tip)
        turn(eye, 1, p.yaw)

        // 齐次 w = d - z。偏心投影项与 w 同乘，近大远小不会让盘底朝屏心飘。
        val d = p.depth
        val x = p.x / 180f - 1f
        val y = 1f - 2f * p.y / height
        clip[0] = p.width * d / 180f
        // 场景机位与空景同一光轴。晚餐居中画幅上下延展，不拉伸原片的纵横比。
        clip[5] = 2f * p.width * d * (local / height + p.sceneWeight / p.sceneHeight)
        clip[8] = -x * local
        clip[9] = -y * local
        clip[10] = 1f - d // 盘和食物在盘底半径 1 以内，近裁面 z = 1。
        clip[11] = -1f
        clip[12] = x * d
        clip[13] = y * d
        clip[15] = d
    }

    // 列主序矩阵右乘绕轴的右手旋转。相邻两列是与该轴正交的平面。
    private fun turn(m: FloatArray, axis: Int, degrees: Float) {
        if (degrees == 0f) return
        val theta = Math.toRadians(degrees.toDouble())
        val c = cos(theta).toFloat()
        val s = sin(theta).toFloat()
        val a = (axis + 1) % 3 * 3
        val b = (axis + 2) % 3 * 3
        for (i in 0..2) {
            val x = m[a + i]
            val y = m[b + i]
            m[a + i] = c * x + s * y
            m[b + i] = c * y - s * x
        }
    }
}
