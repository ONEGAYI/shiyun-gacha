package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.ColorMatrixColorFilter
import android.graphics.LightingColorFilter
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Shader

/** 晨窗：各幅原画只解码一次，窗扇和雀身按关节投影，风、眼睑、石面光影用网格。 */
internal class SparrowStage(context: Context, quality: Quality) {
    private val rig: SparrowRig
    private val parts: MutableList<Bitmap>
    private val veil: Int
    private val matrix = Matrix()
    private val outline = Path()
    private val brush = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val dark = LightingColorFilter(0xff999999.toInt(), 0)
    private val backlight = ColorMatrixColorFilter(floatArrayOf(
        1.16f,0f,0f,0f,0f, 0f,1.16f,0f,0f,0f, 0f,0f,1.16f,0f,0f, 0f,0f,0f,1f,0f
    ))
    private val shade = LinearGradient(0f,0f,0f,1f,0x00131720,0xd5131720.toInt(),Shader.TileMode.CLAMP)
    private val vignette = Paint().apply { shader = shade }
    private val render = ::layer
    private var desk: Canvas? = null
    private var margin = 0f

    init {
        val assets = context.assets
        fun bytes(name: String) = assets.open("sparrow/$name.bin").use { it.readBytes() }
        rig = SparrowRig(bytes("rail"), bytes("rig"))
        veil = rig.parts.indexOf("veil")
        val options = BitmapFactory.Options().apply {
            inSampleSize = if (quality == Quality.SAVER) 2 else 1
        }
        parts = rig.parts.mapTo(ArrayList()) { name ->
            assets.open("sparrow/parts/$name.webp").use {
                checkNotNull(BitmapFactory.decodeStream(it, null, options)) { "早雀原画：$name" }
            }
        }
    }

    fun draw(canvas: Canvas, height: Float, index: Int): GustFrame {
        val saved = canvas.save()
        desk = canvas
        try {
            canvas.translate(0f, (height - 640f) * .5f)
            canvas.scale(.5f, .5f)
            margin = (height - 640f).coerceAtLeast(0f)
            val shot = rig.draw(index, render)
            if (margin > 0f) {
                fade(canvas, 0f, -margin)
                fade(canvas, 1280f, margin)
            }
            return shot
        } finally {
            desk = null
            canvas.restoreToCount(saved)
        }
    }

    private fun layer(l: SparrowRig.Layer) {
        val canvas = checkNotNull(desk)
        val bmp = parts[l.part]
        matrix.setValues(l.matrix)
        if (l.cols == 0) matrix.preScale(1f/bmp.width, 1f/bmp.height)
        brush.alpha = l.alpha
        brush.colorFilter = when {
            l.recessed -> dark
            l.part == veil -> backlight
            else -> null
        }
        if (l.clipPoints > 0) {
            outline.rewind()
            outline.moveTo(l.clip[0], l.clip[1])
            for (i in 1 until l.clipPoints) outline.lineTo(l.clip[2*i], l.clip[2*i+1])
            outline.close()
        }
        // 余幅只复用紧贴取景边的四行。镜外的雀爪、幕后的空桌不能直接画到长屏。
        val bleed = margin > 0f && (l.above || l.below)
        if (bleed) {
            if (l.above) extend(canvas, bmp, l, 0f)
            if (l.below) extend(canvas, bmp, l, 1280f)
            canvas.save()
            canvas.clipRect(0f, 0f, 720f, 1280f)
        }
        project(canvas, bmp, l)
        if (bleed) canvas.restore()
    }

    private fun project(c: Canvas, bitmap: Bitmap, l: SparrowRig.Layer) {
        if (l.cols == 0) {
            c.drawBitmap(bitmap, matrix, brush)
        } else {
            c.save()
            if (l.clipPoints > 0) c.clipPath(outline)
            c.concat(matrix)
            c.drawBitmapMesh(bitmap, l.cols, l.rows, l.vertices, 0, if (l.lit) l.colors else null, 0, brush)
            c.restore()
        }
    }

    private fun extend(c: Canvas, bmp: Bitmap, l: SparrowRig.Layer, edge: Float) {
        c.save()
        if (edge == 0f) c.clipRect(0f,-margin,720f,0f)
        else c.clipRect(0f,edge,720f,edge+margin)
        c.scale(1f,-margin/4f,0f,edge)
        project(c, bmp, l)
        c.restore()
    }

    private fun fade(c: Canvas, y: Float, length: Float) {
        c.save()
        c.translate(0f, y)
        c.scale(1f, length)
        c.drawRect(0f, 0f, 720f, 1f, vignette)
        c.restore()
    }

    fun release() {
        // 已提交的硬件画布可能仍引用 Bitmap，不抢先 recycle。
        parts.clear()
    }
}
