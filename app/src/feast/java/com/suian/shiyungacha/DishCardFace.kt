package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.text.LineBreaker
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint

/** 折签正面一次印好。整幅无透明像素，随折签的 UV 一起参与遮挡、受光和透视。 */
internal object DishCardFace {
    fun draw(title: String, photo: Bitmap? = null): Bitmap {
        val face = Bitmap.createBitmap(512, 256, Bitmap.Config.ARGB_8888)
        val c = Canvas(face)
        val p = Paint(Paint.ANTI_ALIAS_FLAG)
        c.drawColor(0xff912819.toInt())
        p.color = 0xffedb760.toInt()
        c.drawRect(6f, 6f, 506f, 250f, p)
        p.color = 0xfffff3d6.toInt()
        c.drawRoundRect(10f, 10f, 502f, 246f, 22f, 22f, p)
        p.style = Paint.Style.STROKE
        p.strokeWidth = 2.5f
        p.color = 0xffc7934b.toInt()
        c.drawRoundRect(19f, 19f, 493f, 237f, 14f, 14f, p)

        if (photo != null) {
            // 正方画心保留竖图中央的菜品。右边仍排菜名，缩到小格时也能与同名图签区分。
            val bounds = RectF(25f, 25f, 231f, 231f)
            c.save()
            c.clipPath(Path().apply { addRoundRect(bounds, 11f, 11f, Path.Direction.CW) })
            val scale = bounds.width() / minOf(photo.width, photo.height)
            c.translate(bounds.centerX() - photo.width * scale / 2f, bounds.centerY() - photo.height * scale / 2f)
            c.scale(scale, scale)
            c.drawBitmap(photo, 0f, 0f, Paint(Paint.FILTER_BITMAP_FLAG))
            c.restore()
        }
        c.save()
        val layout = typeset(title, if (photo == null) 388 else 242)
        c.translate(if (photo == null) 30f else 239f, (256 - layout.height) / 2f)
        layout.draw(c)
        c.restore()

        if (photo != null) return face
        // 留一方略有手势的白文朱印，不与长菜名争行宽。
        c.rotate(-5f, 455f, 172f)
        p.style = Paint.Style.FILL
        p.color = 0xffc63820.toInt()
        c.drawRoundRect(428f, 145f, 482f, 199f, 7f, 7f, p)
        p.color = 0xffffe7bd.toInt()
        p.typeface = Typeface.DEFAULT_BOLD
        p.textAlign = Paint.Align.CENTER
        p.textSize = 44f
        c.drawText("吉", 455f, 172f - (p.ascent() + p.descent()) * .5f, p)
        return face
    }

    // 整段交给系统排版，保留混排、连字和 emoji。优先放大字面，长菜名自动均分多行。
    private fun typeset(title: String, width: Int): StaticLayout {
        val ink = TextPaint(Paint.ANTI_ALIAS_FLAG).apply {
            color = 0xff232d2c.toInt()
            typeface = Typeface.create("serif", Typeface.BOLD)
        }
        fun layout(size: Int): StaticLayout {
            ink.textSize = size.toFloat()
            return StaticLayout.Builder.obtain(title, 0, title.length, ink, width)
                .setAlignment(Layout.Alignment.ALIGN_CENTER)
                .setIncludePad(false)
                .setUseLineSpacingFromFallbacks(true)
                .setBreakStrategy(LineBreaker.BREAK_STRATEGY_BALANCED)
                .build()
        }
        var small = 16
        var large = 128
        while (small < large) {
            val size = (small + large + 1) / 2
            if (layout(size).height <= 198) small = size else large = size - 1
        }
        return layout(small)
    }
}
