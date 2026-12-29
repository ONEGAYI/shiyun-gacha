package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RadialGradient
import android.graphics.RectF
import android.graphics.RenderNode
import android.graphics.Shader
import android.os.Build
import androidx.annotation.RequiresApi
import kotlin.math.ceil
import kotlin.math.hypot

/** 折夜成席 V30.4。取景、纸翼和首盘严格同一拍；回放/跳帧不依赖前一拍的状态。 */
internal class PaperStage(context: Context, quality: Quality) {
    private var scene: PaperScene? = PaperScene(PaperAssets(context, quality == Quality.SAVER))

    fun draw(canvas: Canvas, height: Float, index: Int): FoldFrame =
        checkNotNull(scene).draw(canvas, height, index)

    fun release() {
        // RenderThread 可能还持有末帧的纹理，交由系统在绘制完毕后回收。
        scene = null
    }
}

internal class PaperAssets(context: Context, val saver: Boolean) {
    private val assets = context.assets
    private val options = BitmapFactory.Options().apply { inSampleSize = if (saver) 2 else 1 }

    fun data(name: String) = assets.open("fold/$name.bin").use { it.readBytes() }
    fun lens() = assets.open("fold/hinges.bin").use { FoldLens(data("rail"), it) }
    fun image(name: String) = assets.open("fold/stock/$name.webp").use {
        checkNotNull(BitmapFactory.decodeStream(it, null, options)) { "无法解码折夜纸片 $name" }
    }
}

/** 只保留当前一拍。画幅变化、跳拍或系统收回显示列表，都要从当前轨道重新录制。 */
internal class PaperReplay {
    private var index = -1
    private var height = 0f

    inline fun record(frame: Int, height: Float, valid: Boolean, paint: () -> Unit) {
        if (valid && index == frame && this.height == height) return
        index = -1
        paint()
        index = frame
        this.height = height
    }
}

private class PaperScene(source: PaperAssets) {
    private val lens = source.lens()
    private val room = PaperRoom(source)
    private val river = source.image("river")
    private val quay = source.image("quay")
    private val mat = source.image("mat")
    private val waves = PaperWater(source.data("waves"))
    private val gold = PaperGold(source)
    private val front = Array(8) { source.image("a$it") }
    private val back = Array(8) { source.image("b$it") }
    private val paper = if (source.saver) PaperMesh(10, 8) else PaperMesh(18, 14)
    private val colours = IntArray(paper.xy.size/2)
    private val image = Paint(Paint.FILTER_BITMAP_FLAG)
    private val rim = Path()
    private val edge = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        style = Paint.Style.STROKE
        strokeJoin = Paint.Join.ROUND
    }
    private var display: Display? = null

    fun draw(c: Canvas, height: Float, index: Int): FoldFrame {
        val frame = lens.at(index)
        if (Build.VERSION.SDK_INT >= 29 && c.isHardwareAccelerated) {
            val list = display ?: Display().also { display = it }
            list.draw(c, height, frame)
        } else {
            paint(c, height, frame)
        }
        return frame
    }

    // 在绘制线程录制原始命令，不拍成位图。父画布仍以窗口的实际倍率栅格化，
    // 同一拍重绘也照常提交，盘、影和入格动效继续独立取样。
    @RequiresApi(29)
    private inner class Display {
        private val node = RenderNode("PaperStage")
        private val replay = PaperReplay()

        fun draw(c: Canvas, height: Float, frame: FoldFrame) {
            replay.record(frame.index, height, node.hasDisplayList()) {
                node.setPosition(0, 0, FoldFrame.WIDTH, ceil(height).toInt())
                val target = node.beginRecording()
                try {
                    paint(target, height, frame)
                } finally {
                    node.endRecording()
                }
            }
            c.drawRenderNode(node)
        }
    }

    private fun paint(c: Canvas, height: Float, frame: FoldFrame) {
        val f = frame.index
        val p = frame.sheet
        c.save()
        // 高屏直接延展舞台的纵向视野，不把同一条窗棂或纸边拉成色块。
        c.translate(0f, (height-640f)*.5f)
        room.draw(c, p)
        val t = f.toFloat()
        val close = smooth(28f,88f,t) - smooth(180f,203f,t)
        val lift = smooth(72f,98f,t) - smooth(181f,202f,t)
        for (i in 0..8) {
            val n = p.layer(i)
            val scale = p.edgeScale(n)
            if (n != 8 && p.outside(n, height, scale)) continue
            val reverse = n != 8 && p.back(n)
            val bitmap = when {
                n == 8 -> if (f < 140) river else mat
                reverse -> back[n]
                else -> front[n]
            }
            paper.leaf(p, n)
            light(n, reverse, close, lift)
            c.drawBitmapMesh(bitmap, paper.columns, paper.rows, paper.xy, 0, colours, 0, image)
            edge(c, p, n, reverse, scale)
            if (n == 8) {
                // 收匣后才展平两岸。内盖遮严时不向画布提交不可见的水光。
                if (f < 136 || f >= 182) waves.draw(c, p, f)
                if (f < 136) {
                    val relief = 1f - .91f*smooth(67f,126f,t)
                    paper.plane(p, -10f, 9f, p.bed+.061f+.62f*relief, 20f, 12f, false)
                    c.drawBitmapMesh(quay, paper.columns, paper.rows, paper.xy, 0, null, 0, image)
                }
            }
        }
        gold.draw(c, f)
        c.restore()
    }

    private fun light(n: Int, reverse: Boolean, close: Float, lift: Float) {
        val level = when {
            n == 8 -> 1f - .52f*close
            reverse && n < 4 -> .69f
            reverse -> .91f
            n == 3 || n == 7 -> 1f - .39f*lift
            n == 2 || n == 6 -> 1f - .21f*lift
            else -> .95f - .34f*close
        }
        var i = 0
        for (j in 0..paper.rows) {
            val along = j.toFloat()/paper.rows
            // 墙根的夹缝吸光，翻到外面的金山仍有一面受光。
            val shade = level - (if (n < 4) .13f*close*(1-along) else 0f)
            val value = (255f*shade).toInt().coerceIn(0,255)
            val rgb = 0xff000000.toInt() or (value*0x10101)
            for (k in 0..paper.columns) colours[i++] = rgb
        }
    }

    private fun edge(c: Canvas, p: PaperSheet, n: Int, reverse: Boolean, scale: Float) {
        rim.rewind()
        rim.moveTo(p.x(n,0), p.y(n,0))
        for (i in 1..3) rim.lineTo(p.x(n,i), p.y(n,i))
        rim.close()
        edge.color = 0xff372338.toInt()
        edge.strokeWidth = paperRimWidth(scale)
        c.drawPath(rim,edge)
        edge.strokeWidth = maxOf(.42f,.06f*scale)
        edge.color = if (reverse) 0xffc49575.toInt() else 0xff916d64.toInt()
        c.drawPath(rim,edge)
    }
}

/** 固定灯位、分离景深。桌上茶盏和灯笼近似旋转体，中心由原三维坐标投影。 */
private class PaperRoom(source: PaperAssets) {
    private val hills = source.image("hills")
    private val window = source.image("window")
    private val table = source.image("table")
    private val lantern = source.image("lamp")
    private val cup = source.image("cup")
    private val room = if (source.saver) PaperMesh(32,16) else PaperMesh(54,26)
    private val image = Paint(Paint.FILTER_BITMAP_FLAG)
    private val path = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = 0xb520111f.toInt() }
    private val shadow = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        shader = RadialGradient(0f,0f,1f, intArrayOf(0xba0e0311.toInt(),0x740d0310,0x000e0410),
            floatArrayOf(0f,.49f,1f), Shader.TileMode.CLAMP)
    }
    private val glow = Paint().apply {
        shader = RadialGradient(0f,0f,1f, 0x5bff9661,0x00ff9653,Shader.TileMode.CLAMP)
    }
    private val rect = RectF()
    private val xy = FloatArray(4)
    private val lamps = floatArrayOf(-43f,33f,25f, -23f,35f,17.8f, 11f,36f,31f, 38f,32f,22f)

    fun draw(c: Canvas, p: PaperSheet) {
        c.drawColor(0xff281d3e.toInt())
        room.plane(p,-150f,62f,80f,300f,104f,true)
        plane(c,hills)
        room.plane(p,-111f,41f,80f,222f,88f,true)
        plane(c,window)
        room.plane(p,-86f,36f,0f,172f,90f,false)
        plane(c,table)
        val m = p.values
        val focal = hypot(m[0]-180f*m[8],m[1]-180f*m[9])
        val d = PaperMesh.project(m,.235f*p.bed,-.54f*p.bed,0f,xy,0)
        val radius = 17f*focal/d
        bloom(c, shadow, radius, radius*(-m[10]))
        val size = 5f*focal/PaperMesh.project(m,-16.7f,17.8f,0f,xy,0)
        bloom(c, shadow, size, size*(-m[10]))
        val half = 5f*focal/PaperMesh.project(m,-16.7f,17.8f,2.5f,xy,0)
        sprite(c, cup, half, half)
        for (i in lamps.indices step 3) {
            val x = lamps[i]
            val y = lamps[i+1]
            val z = lamps[i+2]
            val depth = PaperMesh.project(m,x,y,z,xy,0)
            if (depth < 8f) continue
            val w = 4f*focal/depth
            if (xy[0] < -w || xy[0] > 360+w) continue
            PaperMesh.project(m,x,y,z+54f,xy,2)
            path.strokeWidth = maxOf(.6f,.029f*w)
            c.drawLine(xy[0],xy[1],xy[2],xy[3],path)
            bloom(c, glow, w*1.5f, w*1.5f)
            sprite(c,lantern,w,1.4f*w)
        }
    }

    private fun plane(c: Canvas, bitmap: Bitmap) {
        c.drawBitmapMesh(bitmap,room.columns,room.rows,room.xy,0,null,0,image)
    }

    private fun sprite(c: Canvas, bitmap: Bitmap, w: Float, h: Float) {
        rect.set(xy[0]-w,xy[1]-h,xy[0]+w,xy[1]+h)
        c.drawBitmap(bitmap,null,rect,image)
    }

    private fun bloom(c: Canvas, fill: Paint, w: Float, h: Float) {
        c.save()
        c.translate(xy[0],xy[1])
        c.scale(w,h)
        c.drawCircle(0f,0f,1f,fill)
        c.restore()
    }
}
