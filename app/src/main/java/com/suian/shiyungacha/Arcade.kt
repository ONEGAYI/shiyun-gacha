package com.suian.shiyungacha

import kotlin.math.abs
import kotlin.math.floor
import kotlin.math.sqrt
import kotlin.math.exp

/**
 * 绕河的长廊：所有位移只取决于摊位在轨道上的坐标，不知道另一侧是什么。
 * 让 i 和 i+1 的分界处真实站一根近景木柱；远景按像素射线与同一柱面的交点选取。
 */
internal class Arcade private constructor(val left: Int, val right: Int, val position: Float) {
    companion object {
        const val PITCH = 3.38f
        const val POST_DEPTH = 1.45f
        fun sample(position: Float, count: Int): Arcade {
            require(count > 0)
            val left = floor(position).toInt().coerceIn(0, maxOf(0, count - 2))
            return Arcade(left, minOf(count-1, left+1), position)
        }
    }

    val postX get() = x(left) + PITCH * .5f
    fun x(index: Int) = (index - position) * PITCH
    fun yaw(index: Int) = (position - index) * 21f
    fun recess(index: Int): Float {
        val separation = abs(index - position).coerceAtMost(1f)
        return -.50f * separation * separation * (3f - 2f * separation)
    }
}

/** 同一个透视方程供桌面、主角、倒影、蒸汽、木柱和离屏剔除使用。 */
internal class Portico(val aspect: Float) {
    companion object {
        const val Y = 2.45f
        const val Z = 4.5f
        const val AIM = .65f
        const val STANDOFF = Z - Arcade.POST_DEPTH
        private const val DY = Y - AIM
        private val distance = sqrt(DY * DY + Z * Z)
        val sinPitch = DY / distance
        val cosPitch = Z / distance
    }
    val fx = distance / 2.76f * minOf(1f, .504f / aspect)
    val fy = fx * aspect
    val halfWidth = edge(.5f, 0f)
    fun edge(x:Float, screenY:Float) =
        STANDOFF * x / (fx * (cosPitch + (screenY-.5f) * sinPitch / fy))
    fun intersectionY(screenY:Float): Float {
        val v = (screenY-.5f)/fy
        return Y + STANDOFF * (v*cosPitch-sinPitch)/(cosPitch+v*sinPitch)
    }
    fun drawLeft(postX: Float) = postX >= -halfWidth
    fun drawRight(postX: Float) = postX <= halfWidth
}

/** 渲染采样时钟与 Compose 输入可能错一拍。把一拍内挤到的位移分摊，最多落后 0.04 页。 */
internal class RailFilter {
    private var last: Long? = null
    private var value = 0f
    fun sample(target: Float, vsyncNs: Long): Float {
        val dt = last?.let { vsyncNs-it } ?: Long.MAX_VALUE
        last = vsyncNs
        value = when {
            dt > 120_000_000L || abs(target-value)<.00035f -> target
            else -> target-((target-value)*exp(-dt/19_500_000f)).coerceIn(-.04f,.04f)
        }
        return value
    }
}
