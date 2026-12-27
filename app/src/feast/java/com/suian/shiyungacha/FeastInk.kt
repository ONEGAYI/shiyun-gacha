package com.suian.shiyungacha

import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Shader
import kotlin.math.cos
import kotlin.math.sin

internal object FeastInkMotion {
    // 印面的局部坐标为 1000 × 250，波纹半径则以食器宽为单位。
    const val stars = 5
    const val radius = 64f
    fun starX(i: Int) = (i - 2) * 148f
    fun starY(i: Int) = -.058f * starX(i)
    fun brushTip(t: Float) = -500f + 1000f * smooth(t / .72f)
    fun starScale(i: Int, t: Float) = smooth((t - .24f - .12f * i) / .26f)

    fun waveRadius(t: Float) = .54f - .32f * (1f - t) * (1f - t)
    fun waveAlpha(t: Float) = smooth(t / .14f) * (1f - smooth((t - .14f) / .86f))

    private fun smooth(value: Float): Float {
        val u = value.coerceIn(0f, 1f)
        return u * u * (3f - 2f * u)
    }
}

/** 只按调用方的时钟取样，跳过、回看和多格同时绘制都不积累状态。 */
internal class FeastInk {
    private val motion = FeastInkMotion
    private val red = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = LinearGradient(0f, -89f, 12f, 85f,
            intArrayOf(0xfffc693c.toInt(), 0xffe2381d.toInt(), 0xffa41c14.toInt()),
            null, Shader.TileMode.CLAMP)
    }
    private val gold = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = LinearGradient(22f, -48f, -16f, 56f,
            0xffffffe7.toInt(), 0xffffcb67.toInt(), Shader.TileMode.CLAMP)
    }
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG)

    // 侧锋顿笔，向右上提锋。两缘保留分叉，不用图层擦除飞白。
    private val swipe = Path().apply {
        moveTo(-481f, 4f)
        lineTo(-447f, -48f)
        lineTo(-436f, -39f)
        quadTo(-364f, -78f, -200f, -72f)
        lineTo(-281f, -64f)
        cubicTo(-110f, -78f, 201f, -76f, 449f, -115f)
        lineTo(402f, -97f)
        lineTo(484f, -108f)
        lineTo(429f, -80f)
        lineTo(465f, -82f)
        quadTo(417f, -53f, 410f, -32f)
        lineTo(465f, -46f)
        lineTo(425f, -18f)
        lineTo(438f, -18f)
        lineTo(383f, 22f)
        lineTo(423f, 16f)
        quadTo(371f, 50f, 220f, 62f)
        lineTo(282f, 49f)
        cubicTo(75f, 80f, -195f, 76f, -408f, 115f)
        lineTo(-379f, 98f)
        lineTo(-442f, 106f)
        lineTo(-434f, 89f)
        quadTo(-493f, 67f, -458f, 1f)
        close()
    }
    private val bristles = Path().apply {
        moveTo(-500f, 69f)
        quadTo(-483f, -1f, -436f, -58f)
        lineTo(-468f, 8f)
        close()
        moveTo(-411f, -69f)
        quadTo(-197f, -84f, 6f, -83f)
        lineTo(-324f, -62f)
        close()
        moveTo(45f, 80f)
        quadTo(349f, 36f, 439f, 23f)
        quadTo(353f, 60f, 45f, 80f)
        moveTo(327f, -54f)
        lineTo(500f, -101f)
        lineTo(453f, -76f)
        close()
    }
    private val star = Path().apply {
        for (i in 0 until 16) {
            val r = when (i % 4) {
                0 -> motion.radius
                2 -> 45f
                else -> 24f
            }
            val angle = i * Math.PI / 8.0
            val x = r * cos(angle).toFloat()
            val y = r * sin(angle).toFloat()
            if (i == 0) moveTo(x, y) else lineTo(x, y)
        }
        close()
    }
    private val heart = Path().apply {
        moveTo(0f, -20f)
        lineTo(13f, 0f)
        lineTo(0f, 20f)
        lineTo(-13f, 0f)
        close()
    }

    fun seal(c: Canvas, cx: Float, y: Float, width: Float, t: Float) {
        if (width <= 0f || t <= 0f) return
        c.save()
        c.translate(cx, y)
        c.scale(width / 1000f, width / 1000f)
        c.clipRect(-500f, -125f, motion.brushTip(t), 125f)
        c.drawPath(swipe, red)
        ink.color = 0xdff4502a.toInt()
        c.drawPath(bristles, ink)
        ink.color = 0xffffc86b.toInt()
        c.drawCircle(-412f, 32f, 8f, ink)
        c.drawCircle(392f, -39f, 7f, ink)
        for (i in 0 until motion.stars) {
            val s = motion.starScale(i, t)
            if (s == 0f) break
            c.save()
            c.translate(motion.starX(i), motion.starY(i))
            c.scale(s, s)
            ink.color = 0xff9a1c15.toInt()
            c.translate(-3f, 6f)
            c.drawPath(star, ink)
            c.translate(3f, -6f)
            c.drawPath(star, gold)
            c.drawPath(heart, red)
            c.restore()
        }
        c.restore()
    }

    private val halo = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(0f, 0f, 1f,
            intArrayOf(0x00ffb441, 0x00ffb441, 0xffffd067.toInt(), 0x00ffcb52),
            floatArrayOf(0f, .47f, .81f, 1f), Shader.TileMode.CLAMP)
    }
    private val ripple = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        color = 0xffffdf89.toInt()
    }

    fun landing(c: Canvas, cx: Float, cy: Float, w: Float, t: Float) {
        if (w <= 0f || t <= 0f || t >= 1f) return
        val r = motion.waveRadius(t)
        val a = motion.waveAlpha(t)
        c.save()
        c.translate(cx, cy)
        c.scale(w, w)
        c.save()
        c.scale(r * 1.2f, r * .28f)
        halo.alpha = (89 * a).toInt()
        c.drawCircle(0f, 0f, 1f, halo)
        c.restore()
        ripple.strokeWidth = .007f - .004f * t
        ripple.alpha = (211 * a).toInt()
        c.drawOval(-r, -r * .23f, r, r * .23f, ripple)

        // 碎金只沿盘的两侧轻轻上浮。
        ink.color = 0xffffe6a5.toInt()
        for (i in 0..5) {
            val side = if (i % 2 == 0) -1f else 1f
            val x = side * (.27f + i % 3 * .072f + .13f * t)
            val y = .054f - (i * 5 % 7) * .019f - (.09f + .019f * i) * t
            val size = .007f + .003f * (i % 3)
            ink.alpha = (a * (225 - 13 * i)).toInt()
            c.save()
            c.translate(x, y)
            c.rotate(13f * i - 25f)
            c.scale(size / 20f, size / 20f)
            c.drawPath(heart, ink)
            c.restore()
        }
        c.restore()
    }

    private val mist = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(0f, 0f, 1f,
            0xfffff9e6.toInt(), 0x00fff9e6, Shader.TileMode.CLAMP)
    }

    fun steam(c: Canvas, cx: Float, cy: Float, w: Float, seconds: Float, strength: Float) {
        if (w <= 0f || strength <= 0f) return
        val power = strength.coerceAtMost(1f)
        c.save()
        c.translate(cx, cy)
        c.scale(w, w)
        for (column in -1..1) {
            val clock = seconds * (.49f + .045f * column) + 1f + column * .37f
            for (layer in 0..3) {
                val u = (clock + layer * .25f) % 1f
                val drift = sin(7f * u + 2.4f * column + seconds * 1.65f)
                val x = .14f * column + .05f * u * drift - .035f * u
                val height = if (column == 0) .29f else .235f
                val alpha = if (column == 0) 52 else 35
                mist.alpha = (alpha * power * 4f * u * (1f - u)).toInt()
                c.save()
                c.translate(x, -height * u)
                c.scale(.03f + .059f * u, .073f + .04f * u)
                c.drawCircle(0f, 0f, 1f, mist)
                c.restore()
            }
        }
        c.restore()
    }
}
