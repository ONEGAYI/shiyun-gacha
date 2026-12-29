package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.Shader
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 蜜蜡先裂，八瓣沿原场景的形变键卷成薄箔；最后把月牙和星尖压在纸床上。 */
internal class PaperGold(source: PaperAssets) {
    private val moon = source.image("moon")
    private val wax = source.image("wax")
    private val trace = PaperCuts(source.data("gold"))
    private val image = Paint(Paint.FILTER_BITMAP_FLAG)
    private val ink = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        strokeJoin = Paint.Join.ROUND
        strokeCap = Paint.Cap.ROUND
    }
    private val glow = Paint().apply {
        shader = RadialGradient(0f,0f,1f, 0xffffa64b.toInt(),0x00ff8f47,Shader.TileMode.CLAMP)
    }
    private val contour = Path()
    private val matrix = Matrix()
    private val rect = FloatArray(8)

    fun draw(c: Canvas, frame: Int) {
        val f = frame.toFloat()
        val fire = smooth(163f,168f,f) - smooth(168f,178f,f)
        val fold = smooth(169f,181f,f)
        val home = smooth(206f,218f,f)
        trace.seek(frame)
        while (trace.next()) {
            val xy = trace.xy
            val tag = trace.style
            if (tag == 10 || tag == 11) {
                // 初裂保留原来的冰纹与蜜蜡反光，随每一瓣转动，到纸薄如箔才让给金色切边。
                c.save()
                c.clipPath(contour)
                sticker(c,if (tag == 10) wax else moon,(255f*(1f-smooth(168f,176f,f))).toInt())
                c.restore()
                continue
            }
            if (tag == 0 || tag == 1) {
                val map = if (tag == 0) moon else wax
                val press = smooth(132f,140f,f) - smooth(140f,150f,f)
                if (frame < 164) bloom(c,xy,27f+55f*press)
                sticker(c,map,if (frame < 218) 255 else 191)
                continue
            }
            contour.rewind()
            contour.moveTo(xy[0],xy[1])
            for (i in 1 until trace.count) contour.lineTo(xy[i*2], xy[i*2+1])
            val light = trace.light
            when (tag) {
                2 -> {
                    contour.close()
                    val land = smooth(237f,239f,f) - smooth(239f,245f,f)
                    if (land > 0f) stroke(c,0xffe98138.toInt(),7f, (122f*land).toInt())
                    stroke(c,0xfff2b473.toInt(),1.05f,220)
                }
                8 -> {
                    stroke(c,0xffffa43b.toInt(),2.8f,(90f*fire).toInt())
                    stroke(c,0xfffff1c2.toInt(),1.1f,(255f*fire).toInt())
                }
                9 -> stroke(c,0xffffdb96.toInt(),.74f, (212f*light/255).toInt())
                else -> {
                    contour.close()
                    val value = if (tag == 7) 1f-fold else if (tag == 6) .83f else 0f
                    val r = (light+28f+29f*fire).toInt().coerceAtMost(255)
                    val g = ((light*.77f+30f-62f*value)*(1f-.12f*home)).toInt()
                    val b = (light*.64f-63f*value).toInt()
                    ink.style = Paint.Style.FILL
                    ink.setARGB(255,r,g,b)
                    c.drawPath(contour,ink)
                    stroke(c,0xffffca79.toInt(),.5f, if (tag == 7) 175 else 96)
                }
            }
        }
    }

    private fun bloom(c: Canvas, xy: FloatArray, strength: Float) {
        val cx = (xy[0]+xy[4])*.5f
        val cy = (xy[1]+xy[5])*.5f
        val r = kotlin.math.hypot(xy[0]-cx,xy[1]-cy)*1.36f
        c.save()
        c.translate(cx,cy)
        c.scale(r,r)
        glow.alpha = strength.toInt()
        c.drawCircle(0f,0f,1f,glow)
        c.restore()
    }

    private fun stroke(c: Canvas, color: Int, width: Float, alpha: Int) {
        ink.style = Paint.Style.STROKE
        ink.color = color
        ink.alpha = alpha
        ink.strokeWidth = width
        c.drawPath(contour, ink)
    }

    private fun sticker(c: Canvas, bitmap: Bitmap, alpha: Int) {
        rect[2] = bitmap.width.toFloat()
        rect[4] = rect[2]
        rect[5] = bitmap.height.toFloat()
        rect[7] = rect[5]
        if (matrix.setPolyToPoly(rect,0,trace.xy,0,4)) {
            image.alpha = alpha
            c.drawBitmap(bitmap,matrix,image)
        }
    }
}

/** 六层浮光复用两套原始六边形刀口。先随江面游动，铺成餐笺时收起碗底三列。 */
internal class PaperWater(data: ByteArray) {
    private val stream = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN)
    private val dx = FloatArray(FamilyScene.FOLD.frames*6).also { values ->
        for (i in values.indices) values[i] = stream.float
    }
    private val offsets = IntArray(2)
    private val colours = intArrayOf(0xffffc184.toInt(),0xffffd592.toInt(),0xffcb894d.toInt(),
        0xffe3c7bb.toInt(),0xffb3a1ba.toInt())
    private val paths = Array(colours.size) { Path() }
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val point = FloatArray(2)

    init {
        require(dx.all { it.isFinite() })
        for (i in offsets.indices) {
            offsets[i] = stream.position()
            val count = stream.short.toInt()
            require(count > 0)
            repeat(count) {
                require(stream.get().toInt() in 0..5 && stream.get().toInt() in colours.indices)
                stream.position(stream.position()+24)
            }
        }
        require(!stream.hasRemaining())
    }

    fun draw(c: Canvas, p: PaperSheet, frame: Int) {
        for (path in paths) path.rewind()
        stream.position(offsets[if (frame < 140) 0 else 1])
        val z = p.bed+.061f+if (frame < 140) .055f else .005f
        repeat(stream.short.toInt()) {
            val xShift = dx[6*frame+stream.get()]
            val path = paths[stream.get().toInt()]
            for (j in 0..5) {
                val x = xShift+stream.short/2048f
                val y = stream.short/2048f
                PaperMesh.project(p.values,x,y,z,point,0)
                if (j == 0) path.moveTo(point[0],point[1]) else path.lineTo(point[0],point[1])
            }
            path.close()
        }
        for (j in paths.indices) {
            fill.color = colours[j]
            c.drawPath(paths[j], fill)
        }
    }
}
