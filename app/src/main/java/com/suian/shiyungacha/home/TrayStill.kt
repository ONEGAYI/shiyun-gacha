package com.suian.shiyungacha

import kotlin.math.ceil
import kotlin.math.pow
import kotlin.math.sqrt

/** 非预乘 ARGB。只缓存最终小图，纹理逐槽读取，不把所有贴图常驻在内存。 */
internal class TrayPixels(val width: Int, val height: Int, val argb: IntArray) {
    fun sample(u: Float, v: Float): Int {
        val x = (u * width).toInt().coerceIn(0, width - 1)
        val y = (v * height).toInt().coerceIn(0, height - 1)
        return argb[y * width + x]
    }
}

/**
 * 菜单没有 EGL 窗口。沿用 catalog_stills.py 的 39° 俯视机位和整盘取景，
 * 从上桌用的同一份网格、槽与 UV 拍透明小图。两倍采样，前后面共用深度。
 */
internal class TrayStill(private val tray: PackTray) {
    private companion object {
        const val W = 240 * 2
        const val H = 190 * 2
        const val SIN = .6293204f
        const val COS = .777146f
    }

    private val mesh = tray.mesh
    private val points = FloatArray(mesh.vertices.remaining() / 4)
    private val indices = mesh.indices.asIntBuffer()
    private val depth = FloatArray(W * H) { Float.NEGATIVE_INFINITY }
    private val pixels = IntArray(W * H)

    fun render(decode: (ByteArray) -> TrayPixels?): TrayPixels {
        project()
        if (mesh.slots.isEmpty()) {
            val atlas = if (mesh.textureOffset == tray.bytes.size) null
                else decode(tray.bytes.copyOfRange(mesh.textureOffset, tray.bytes.size))
            draw(0, mesh.indexCount, atlas)
        } else for (slot in mesh.slots) {
            draw(slot.firstIndex, slot.indexCount, tray.texture(slot)?.let(decode))
        }
        return resolve()
    }

    private fun project() {
        mesh.vertices.asFloatBuffer().get(points)
        var left = 1f; var right = -1f
        var top = 1f; var bottom = -1f
        for (i in points.indices step 14) {
            val x = points[i]
            val y = points[i + 1]
            val z = points[i + 2]
            val screenY = z * SIN - y * COS
            points[i + 1] = screenY
            points[i + 2] = y * SIN + z * COS
            left = minOf(left, x); right = maxOf(right, x)
            top = minOf(top, screenY); bottom = maxOf(bottom, screenY)
        }
        val scale = .92f / maxOf((right - left) / W, (bottom - top) / H)
        for (i in points.indices step 14) {
            points[i] = (points[i] - .5f * (left + right)) * scale + .5f * (W - 1)
            points[i + 1] = (points[i + 1] - .5f * (top + bottom)) * scale + .5f * (H - 1)
        }
    }

    private fun draw(start: Int, count: Int, texture: TrayPixels?) {
        val p = points
        for (index in start until start + count step 3) {
            val a = indices[index] * 14
            val b = indices[index + 1] * 14
            val c = indices[index + 2] * 14
            val x0 = p[a]; val y0 = p[a + 1]
            val x1 = p[b]; val y1 = p[b + 1]
            val x2 = p[c]; val y2 = p[c + 1]
            val dx = x1 - x0; val dy = y1 - y0
            val ex = x2 - x0; val ey = y2 - y0
            val det = dx * ey - dy * ex
            if (det == 0f) continue
            val l = ceil(minOf(x0, x1, x2)).toInt()
            val r = maxOf(x0, x1, x2).toInt()
            val t = ceil(minOf(y0, y1, y2)).toInt()
            val bottom = maxOf(y0, y1, y2).toInt()
            for (y in t..bottom) for (x in l..r) {
                val u = ((x - x0) * ey - (y - y0) * ex) / det
                val v = ((y - y0) * dx - (x - x0) * dy) / det
                val w = 1f - u - v
                if (minOf(u, v, w) < -.000001f) continue
                val z = w * p[a + 2] + u * p[b + 2] + v * p[c + 2]
                val offset = y * W + x
                if (z <= depth[offset]) continue
                depth[offset] = z
                pixels[offset] = light(a, b, c, w, u, v, det > 0f, texture)
            }
        }
    }

    // 与上桌着色一致：底色乘贴图、环境遮挡、朝阳与瓷釉高光。无 UV 时 V 存面皮的柔光量。
    private fun light(a: Int, b: Int, c: Int, w: Float, u: Float, v: Float, back: Boolean,
                      texture: TrayPixels?): Int {
        fun at(i: Int) = w * points[a + i] + u * points[b + i] + v * points[c + i]
        val nx = at(3); val ny = at(4); val nz = at(5)
        val norm = (if (back) -1f else 1f) / sqrt(maxOf(1e-12f, nx*nx + ny*ny + nz*nz))
        val eye = (ny * SIN + nz * COS) * norm
        val sky = .5f + .5f * ny * norm
        val dot = (.527f * nx + .753f * ny - .395f * nz) * norm
        val s = at(12); val t = at(13)
        val rgb = if (texture != null && s >= 0) texture.sample(s, t) else 0xffffff
        val flour = if (s < 0) maxOf(0f, t) else 0f
        val diffuse = maxOf(0f, .12f + .88f * dot)
        val key = diffuse + flour * (.5f + .5f * dot - diffuse)
        val gloss = (1f - at(9)) * (1f - .38f * flour)
        val shine = gloss * gloss
        val half = ((dot + eye) / 1.528f).coerceIn(0f, 1f)
        val sun = half.pow(14f + 240f * shine) * (.025f + .57f * shine)
        val grazing = 1f - eye.coerceIn(0f, 1f)
        val rim = grazing * grazing * grazing * (.032f + .17f * shine) * sky
        val ao = at(10)
        val shade = ao * (.27f + .73f * ao) + flour * .5f * ao * (1f - ao)
        fun channel(base: Float, shift: Int, warm: Float, fill: Float, direct: Float, reflected: Float): Int {
            val tint = base * (rgb shr shift and 255) / 255f
            val color = tint + flour * .43f * (warm - tint)
            val lit = shade * (color * color * (fill + key * direct) + sun * warm + rim * reflected)
            val peak = maxOf(0f, lit - .79f)
            return (255f * sqrt(maxOf(0f, lit - peak * peak / (.21f + peak))) + .5f).toInt()
        }
        val r = channel(at(6), 16, 1f, .24f + .30f * sky, .73f, .85f)
        val g = channel(at(7), 8, .91f, .29f + .27f * sky, .61f, .95f)
        val b8 = channel(at(8), 0, .72f, .29f + .28f * sky, .47f, 1f)
        return 0xff000000.toInt() or (r shl 16) or (g shl 8) or b8
    }

    private fun resolve(): TrayPixels {
        val result = IntArray(W * H / 4)
        val offsets = intArrayOf(0, 1, W, W + 1)
        for (i in result.indices) {
            val p = i / (W / 2) * 2 * W + (i % (W / 2)) * 2
            var n = 0; var r = 0; var g = 0; var b = 0
            for (d in offsets) {
                val rgb = pixels[p + d]
                if (rgb == 0) continue
                n++
                r += rgb shr 16 and 255; g += rgb shr 8 and 255; b += rgb and 255
            }
            if (n > 0) result[i] = ((n * 255 / 4) shl 24) or ((r / n) shl 16) or ((g / n) shl 8) or (b / n)
        }
        return TrayPixels(W / 2, H / 2, result)
    }
}
