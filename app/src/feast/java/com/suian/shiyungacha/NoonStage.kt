package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.roundToInt

/** 常规画幅保留原构图。短屏给高杯让出最多 45；略收星印，避开跳过键，不缩小菜名。 */
internal class NoonTitle(height: Float) {
    private val compact = ((744f - height) / 120f).coerceIn(0f, 1f)
    val sealY = (height * .225f - 42f * compact).coerceAtLeast(91f)
    val sealWidth = 220f - 30f * compact
    val nameY = (height * .30125f - 45f * compact).coerceAtLeast(133f)
}

/** 画在 FeastDesk 的 360 宽底层；前景的真实食器由 Serving 用同一毫秒数投影。 */
internal class NoonStage(context: Context) {
    companion object {
        val REVEAL = FamilyScene.NOON.revealMs.toFloat()

        fun sound(music: Boolean, effects: Boolean) = FamilyScene.NOON.sound(music, effects)
    }

    private val source = NoonAssets(context)
    val lens = NoonLens(source.bytes("camera.bin"))
    private val canal = RiverScene(source)
    private val room = NoonRoom(source)
    private val ink = FeastInk()

    fun draw(canvas: Canvas, height: Float, elapsed: Float) {
        val frame = ((REVEAL + elapsed) * .06f).coerceAtLeast(0f)
        canvas.save()
        canvas.scale(360f / 540f, height / 1200f)
        if (frame < 258f) {
            if (frame > 247f) room.draw(canvas, 258f)
            canal.draw(canvas, frame)
        } else {
            room.draw(canvas, frame)
        }
        canvas.restore()
        if (elapsed > -50f && elapsed < 920f) {
            val weight = 1f - smooth(620f, 920f, elapsed)
            val title = NoonTitle(height)
            val y = title.sealY
            canvas.saveLayerAlpha(58f, y-36f, 302f, y+36f, (weight * 255).roundToInt())
            ink.seal(canvas, 180f, y, title.sealWidth, ((elapsed + 50f) / 475f).coerceAtMost(1f))
            canvas.restore()
        }
    }
}

internal class NoonAssets(context: Context) {
    private val assets = context.assets
    private val opaque = BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.RGB_565 }
    fun bytes(file: String) = assets.open("noon/$file").use { it.readBytes() }
    fun image(file: String): Bitmap = assets.open("noon/$file").use {
        checkNotNull(BitmapFactory.decodeStream(it, null, if (file.endsWith(".jpg")) opaque else null)) { file }
    }
}

/** 空台没有任何菜品或题字。每个格点跟随烘焙时射线碰到的表面，而不是整幅图平移。 */
private class NoonRoom(source: NoonAssets) {
    private val map = ByteBuffer.wrap(source.bytes("room.bin")).order(ByteOrder.LITTLE_ENDIAN)
    private val cols = map.int
    private val rows = map.int
    private val keys = IntArray(map.int) { map.int }
    private val planes = keys.map { source.image("room$it.jpg") }
    private val vertices = FloatArray((cols + 1) * (rows + 1) * 2)
    private val grid = map.asShortBuffer()
    private val offsets = IntArray(keys.size)
    private val paint = Paint(Paint.FILTER_BITMAP_FLAG)

    init {
        var next = 0
        for (i in keys.indices) {
            val start = keys[maxOf(0, i - 1)]
            val end = keys[minOf(i + 1, keys.lastIndex)]
            offsets[i] = next - start
            next += end - start + 1
        }
        require(grid.remaining() == next * vertices.size)
    }

    fun draw(c: Canvas, frame: Float) {
        val f = frame.coerceIn(keys.first().toFloat(), keys.last().toFloat())
        val right = keys.indexOfFirst { it >= f }.coerceAtLeast(1)
        val left = right - 1
        val blend = smooth(keys[left].toFloat(), keys[right].toFloat(), f)
        // 较远机位先画，留下微距画幅以外的新物件。两台相机都投到当前快门再接焦。
        if (blend > 0f) surface(c, right, f, 1f)
        if (blend < 1f) surface(c, left, f, 1f - blend)
    }

    private fun surface(c: Canvas, i: Int, frame: Float, alpha: Float) {
        val first = frame.toInt()
        val k = frame - first
        val a = (offsets[i] + first) * vertices.size
        val b = if (k == 0f) a else a + vertices.size
        for (j in vertices.indices) {
            val v = grid[a+j].toFloat()
            vertices[j] = (v + (grid[b+j] - v) * k) * .125f
        }
        paint.alpha = (255f * alpha).roundToInt()
        c.drawBitmapMesh(planes[i], cols, rows, vertices, 0, null, 0, paint)
    }
}
