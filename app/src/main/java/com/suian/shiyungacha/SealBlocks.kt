package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.PorterDuff
import android.graphics.PorterDuffXfermode
import android.graphics.Shader
import androidx.core.graphics.PathParser
import kotlin.math.pow
import kotlin.math.roundToInt

/** V17.3 朱砂拓印。各版只在首次取用时刻一次，实时放映和逐格取景共享。 */
internal object SealBlocks {
    private const val PAPER = 0xfffff7dc.toInt()
    private const val GOLD = 0xffffc46b.toInt()

    val swipe: Bitmap by lazy { plate(55, 95, 610, 202) { vermilion() } }
    val star: Bitmap by lazy { plate(-45, -45, 90, 90) { cut() } }
    val letters: List<Bitmap> by lazy {
        listOf(
            letter(85, 220, SealPaths.tea, SealPaths.teaEdge, SealPaths.teaCuts),
            letter(270, 175, SealPaths.leaf, SealPaths.leafEdge, SealPaths.leafCuts),
            letter(411, 230, SealPaths.egg, SealPaths.eggEdge, SealPaths.eggCuts)
        )
    }

    private fun Canvas.ink(path: String, color: Int, gradient: Shader? = null, erase: Boolean = false) {
        val paint = Paint(Paint.ANTI_ALIAS_FLAG)
        paint.color = color
        paint.shader = gradient
        if (erase) paint.xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_OUT)
        drawPath(checkNotNull(PathParser.createPathFromPathData(path.replace('\n', ' '))), paint)
    }

    private fun Canvas.vermilion() {
        val red = LinearGradient(
            325f, 137f, 351f, 239f,
            intArrayOf(0xfffa6940.toInt(), 0xffeb3a23.toInt(), 0xffc61a13.toInt(), 0xff931d1a.toInt()),
            floatArrayOf(0f, .38f, .82f, 1f), Shader.TileMode.CLAMP
        )
        ink(SealPaths.swipe, 0xff000000.toInt(), red)
        ink(SealPaths.bristles, 0xfff24a2e.toInt())
        ink(SealPaths.glints, 0x49ff8255)
        ink(SealPaths.dryBrush, 0xff000000.toInt(), erase = true)
        grain(31, 7200, 76, 113, 556, 166)
        ink(SealPaths.flecks, GOLD)
    }

    private fun Canvas.cut() {
        ink(SealPaths.starEdge, 0xff971b16.toInt())
        ink(SealPaths.star, PAPER)
        ink(SealPaths.starHeart, 0xffdb291b.toInt())
        ink(SealPaths.starGold, GOLD)
        grain(129, 130, -35, -33, 70, 66)
    }

    private fun letter(x: Int, width: Int, body: String, edge: String, cuts: String): Bitmap =
        plate(x, 245, width, 215) {
            ink(body, PAPER)
            ink(edge, PAPER)
            ink(cuts, 0xaa000000.toInt(), erase = true)
            // 原稿的砂眼沿用上一道划痕的填色 #000a，再叠加每颗的 globalAlpha。
            grain(x, 2100, x, 260, width, 190, opacity = 0xaa)
        }

    private fun Canvas.grain(seed: Int, count: Int, x: Int, y: Int, w: Int, h: Int, opacity: Int = 255) {
        var state = seed.toLong()
        fun rand(): Double {
            state = state * 16807 % 2147483647
            return state / 2147483647.0
        }
        val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
            xfermode = PorterDuffXfermode(PorterDuff.Mode.DST_OUT)
        }
        val tilt = Math.toDegrees(-.25).toFloat()
        // 每颗固定取五次随机数；半径、浓淡、中心、纵横比依次落在原版的位置。
        repeat(count) {
            val radius = .2 + rand().pow(6) * 1.2
            paint.alpha = ((.25 + rand() * .7) * opacity).roundToInt()
            val cx = (x + rand() * w).toFloat()
            val cy = (y + rand() * h).toFloat()
            val rx = radius.toFloat()
            val ry = (radius * (.25 + rand())).toFloat()
            save()
            translate(cx, cy)
            rotate(tilt)
            drawOval(-rx, -ry, rx, ry, paint)
            restore()
        }
    }

    private fun plate(x: Int, y: Int, w: Int, h: Int, carve: Canvas.() -> Unit): Bitmap {
        val block = Bitmap.createBitmap(w * 2, h * 2, Bitmap.Config.ARGB_8888)
        Canvas(block).apply {
            scale(2f, 2f)
            translate(-x.toFloat(), -y.toFloat())
            carve()
        }
        return checkNotNull(block.copy(Bitmap.Config.ARGB_8888, false)).apply {
            density = Bitmap.DENSITY_NONE
        }
    }
}
