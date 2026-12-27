package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

/** 青花釉画的各层。540 × 1200 与原片共用桥脚、眼高和叶舟轨迹。 */
internal class RiverScene(source: NoonAssets) {
    private val film = Rail(source.bytes("river.bin"), 0, 258, 12)
    private val pose = FloatArray(12)
    private val steps = intArrayOf(0, 20, 27, 34, 42, 54)
    private val glaze = steps.map { source.image("glaze$it.jpg") }
    private val eyes = steps.map { FloatArray(12).also { row -> film.sample(it.toFloat(), row) } }
    private val bank = source.image("shore.jpg")
    private val bridge = source.image("bridge.png")
    private val tunnel = source.image("vault.png")
    private val willow = source.image("willow.png")
    private val leaf = source.image("leaf.png")
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val rect = RectF()
    private val mouth = Path()
    private val ripples = FloatArray(21 * 45 * 2)

    fun draw(c: Canvas, frame: Float) {
        film.sample(frame, pose)
        // 后十一格让水面收光，叶舟停在瓷匙上的三维位置。
        val fade = 1f - smooth(247f, 258f, frame)
        if (fade < 1f) c.saveLayerAlpha(0f, 0f, 540f, 1200f, alpha(fade))
        if (frame >= 52f) canal(c, frame)
        if (frame < 66f) {
            // 碗腹的放大倍率在最后一段已与桥身分开，转而跟住桥脚。
            val left = steps.indexOfLast { it <= frame }
            val right = minOf(left + 1, steps.lastIndex)
            val k = if (left == right) 0f else smooth(steps[left].toFloat(), steps[right].toFloat(), frame)
            val opacity = 1f - smooth(52f, 66f, frame)
            bowl(c, left, opacity)
            if (k > 0f) bowl(c, right, k * opacity)
        }
        skiff(c, frame / 60f)
        if (fade < 1f) c.restore()
    }

    private fun bowl(c: Canvas, i: Int, opacity: Float) {
        val eye = eyes[i]
        // 釉下桥拱在碗占满画幅后不再跟着碗沿无限放大。
        val zoom = minOf(pose[11], 1900f) / minOf(eye[11], 1900f)
        val x = pose[5] - eye[5] * zoom
        val y = pose[10] - eye[10] * zoom
        ink.alpha = alpha(opacity)
        // 围绕原桥脚投影；只有急推时刚露出的四周余幅需要伸展到屏外。
        var k = 0
        for (row in 0..44) {
            val top = maxOf(0f, 1f - row / 13f)
            val bottom = maxOf(0f, 1f - (44 - row) / 13f)
            val py = y + row * 1200f * zoom / 44f - top * top * maxOf(0f, y + 1f) +
                bottom * bottom * maxOf(0f, 1201f - y - 1200f * zoom)
            for (col in 0..20) {
                val left = maxOf(0f, 1f - col / 7f)
                val right = maxOf(0f, 1f - (20 - col) / 7f)
                ripples[k++] = x + col * 27f * zoom - left * left * maxOf(0f, x + 1f) +
                    right * right * maxOf(0f, 541f - x - 540f * zoom)
                ripples[k++] = py
            }
        }
        c.drawBitmapMesh(glaze[i], 20, 44, ripples, 0, null, 0, ink)
    }

    private fun canal(c: Canvas, frame: Float) {
        val x = pose[5]
        val horizon = pose[6]
        val near = pose[7]
        val eye = pose[8]
        val height = pose[9]
        val t = frame / 60f
        // 远岸的窗格比桥脚退得慢，映入水下的部分随水面分段折射。
        val zoom = .79f + .21f * smooth(22f, -2.28f, near)
        val cx = x - 28f * sin((4.30f - 1.68f) * 3.25f) - eye * 23f
        val top = horizon - 865f * zoom
        var k = 0
        for (row in 0..44) {
            val y = top + row * 1800f * zoom / 44f
            val wet = smooth(horizon, horizon + 360f, y)
            for (col in 0..20) {
                val phase = row * 2.39f + .8f * col + t * 8f
                ripples[k++] = cx + (col - 10) * 54f * zoom + wet * 12f * sin(phase)
                ripples[k++] = y + wet * 5f * cos(phase * .67f)
            }
        }
        ink.alpha = 255
        c.drawBitmapMesh(bank, 20, 44, ripples, 0, null, 0, ink)
        // 垂柳、内券石、桥面三段深度。越过近桥之后仍有桥腹从头顶掠过。
        branch(c, -1, 4.5f, t)
        branch(c, 1, 6.2f, t)
        val exit = near + 3.43f
        if (exit > 1f && frame > 100f) {
            // 拱腹只能从桥洞和倒影内看见，绝不把整块券石纹理画在栏杆外的天上。
            c.save()
            if (near > 1f) {
                val front = 480f / near
                mouth.rewind()
                mouth.addCircle(x - eye * front, horizon + height * front, 2.86f * front, Path.Direction.CW)
                c.clipPath(mouth)
            }
            val far = 480f / exit
            val r = 2.85f * 4f * far
            val u = x - eye * far
            val v = horizon + height * far
            rect.set(u - r, v - r, u + r, v + r)
            ink.alpha = alpha(smooth(100f, 146f, frame))
            c.drawBitmap(tunnel, null, rect, ink)
            c.restore()
        }
        if (near > 1f) {
            val p = 480f / near
            val base = horizon + height * p
            val center = x - eye * p
            val tall = 785f / 132 * p
            rect.set(center - 7f * p, base - tall, center + 7f * p, base)
            ink.alpha = 255
            c.drawBitmap(bridge, null, rect, ink)
            reflection(c, bridge, center, base, 14f * p, tall, t)
        }
        branch(c, -1, -6.4f, t)
        branch(c, 1, -3f, t)
        water(c, t, horizon)
    }

    private fun branch(c: Canvas, side: Int, z: Float, t: Float) {
        val distance = pose[7] + z
        if (distance <= 1.5f) return
        val p = 480f / distance
        val margin = 3.9f * (1f - smooth(.42f, 1.90f, t))
        val x = pose[5] + (side * (4.21f + margin) - pose[8]) * p + 9f * sin(t * 4 + side)
        val y = pose[6] - .9f * p
        c.save()
        c.translate(x, y)
        c.scale(-side.toFloat(), 1f)
        rect.set(-2.725f * p, -7.36f * p, 2.725f * p, 0f)
        ink.alpha = 236
        c.drawBitmap(willow, null, rect, ink)
        c.restore()
    }

    private fun reflection(c: Canvas, b: Bitmap, x: Float, y: Float, w: Float, h: Float, t: Float) {
        var k = 0
        for (row in 0..44) {
            val v = (44 - row) / 44f
            for (col in 0..20) {
                val phase = t * 9f + row * 2.8f + col * .71f
                ripples[k++] = x + w * (col / 20f - .5f) + v * 23f * sin(phase)
                ripples[k++] = y + v * (h + 16f * cos(phase * 2.4f))
            }
        }
        ink.alpha = 217
        c.drawBitmapMesh(b, 20, 44, ripples, 0, null, 0, ink)
    }

    private fun water(c: Canvas, t: Float, horizon: Float) {
        val dark = smooth(3.27f, 3.86f, t) * (1 - smooth(4f, 4.42f, t))
        ink.strokeWidth = 1.6f
        for (i in 0 until 120) {
            val x = (i * 153.2f) % 540 + 14f * cos(i + t * 4f)
            val y = horizon + (i * 63.7f + 97f * t) % 735
            val s = .5f + .5f * sin(i * 71.7f + t * 9f)
            ink.color = if (i % 5 == 0) 0xffffde88.toInt() else 0xffe5f5ff.toInt()
            ink.alpha = (115 * s * s * (1f - .8f * dark)).roundToInt()
            c.drawLine(x, y, x + 3f + 23f * s, y + .8f, ink)
        }
    }

    private fun skiff(c: Canvas, t: Float) {
        if (t < .21f) return
        val x = pose[0]
        val y = pose[1]
        val w = pose[2]
        val turn = pose[3]
        val spin = pose[4]
        val wake = smooth(.72f, .97f, t) * (1f - smooth(4.13f, 4.3f, t))
        ink.strokeWidth = 2f
        if (wake > 0f) {
            val gap = minOf(abs(t - 2.06f), abs(t - 3.57f), abs(t - 4.4f))
            for (j in 0..10) {
                val v = y + 20f + minOf(100f, gap * 255f) + 3 * j
                val u = x + 14f * sin(v * .4f + t * 6f) + 8f * sin(j + t * 9)
                val r = (16f + 13f * cos(.5f * j - 1)) * (1f - j * .067f)
                ink.color = 0xffffcc5a.toInt()
                ink.alpha = (wake * (133 - 8 * j)).roundToInt()
                c.drawLine(u - r, v, u + r, v + 1f, ink)
            }
            ink.style = Paint.Style.STROKE
            for (touch in touches) {
                val k = (t - touch) / .48f
                if (k !in 0f..1f) continue
                val u = 24 + 270 * k
                val v = 7 + 57 * k
                val base = y + 15 + 453 * k * k
                rect.set(x - u, base - v, x + u, base + v)
                ink.color = 0xffffedae.toInt()
                ink.alpha = (192 * wake * (1 - k)).roundToInt()
                c.drawArc(rect, 12f, 320f, false, ink)
            }
            ink.style = Paint.Style.FILL
        }
        c.save()
        c.translate(x, y)
        c.rotate(turn)
        c.scale(w / 180f, w * spin / 180f)
        ink.alpha = 255
        rect.set(-160f, -160f, 160f, 160f)
        c.drawBitmap(leaf, null, rect, ink)
        c.restore()
    }

    private val touches = floatArrayOf(.75f, 2.06f, 3.57f)
    private fun alpha(value: Float) = (value * 255).roundToInt().coerceIn(0, 255)
}
