package com.suian.shiyungacha

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.Rect
import android.graphics.RectF
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlin.math.roundToInt

/** 晨光三道菜共用放映帧。家庭奖池里的同名自定义菜不带三字版。 */
internal object SealCue {
    fun matches(dish: String, hasInk: Boolean) = DishReveal.entries.any {
        it.title == dish && (it.ink != null) == hasInk
    }
    fun sample(source: Float, firstFrame: Int?) = firstFrame?.toFloat() ?: SealMotion.frame(source)
    fun visible(source: Float, firstFrame: Int?) = sample(source, firstFrame) > 503f

    // 原稿最下缘 y=446；给呼吸与回弹留出余量。短屏不裁掉“茶”的竖钩。
    fun scale(width: Float, bandHeight: Float) = minOf(width / 720f, bandHeight / 460f)
}

@Composable
internal fun PrepareSeal(dish: String?, ink: ImageBitmap? = null) {
    if (dish != null && SealCue.matches(dish, ink != null)) LaunchedEffect(dish, ink) {
        // 趁镜头还在云上就刻好字版，不把制版和上传都挤到起笔那一拍。
        withContext(Dispatchers.Default) {
            SealBlocks.swipe.prepareToDraw()
            SealBlocks.star.prepareToDraw()
            ink?.prepareToDraw()
            if (dish == "茶叶蛋") SealBlocks.letters.forEach { it.prepareToDraw() }
            if (ink != null && dish.endsWith('蛋')) SealBlocks.letters.last().prepareToDraw()
        }
    }
}

/** 同一组固定拓片用于手机和离线取景；每帧只动裁口、位姿和墨色浓淡。 */
internal class SealPrinter(private val dish: String, private val ink: Bitmap?) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG or Paint.FILTER_BITMAP_FLAG)
    private val nib = Path()
    private val left = floatArrayOf(85f, 270f, 411f)
    // titles.py 按原稿三块印模的双倍宽度横排。只动取样框，不逐帧裁图。
    private val cells = arrayOf(Rect(0, 0, 440, 430), Rect(440, 0, 790, 430), Rect(790, 0, 1250, 430))
    private val dest = RectF()

    init {
        require(ink == null || (ink.width == 1250 && ink.height == 430))
    }

    // 腕势沿斜线向右上方提。裁口留出长短不同的笔毫，避免像矩形擦除。
    private fun leadingEdge(front: Float): Path = nib.apply {
        rewind()
        moveTo(0f, 0f)
        lineTo(front + 27f, 0f)
        lineTo(front + 27f, 211f - (front - 62f) * .24f)
        rLineTo(-26f,15f); rLineTo(31f,-6f); rLineTo(-23f,12f)
        rLineTo(16f,-2f); rLineTo(-12f,9f); rLineTo(28f,-6f); rLineTo(-30f,16f)
        rQuadTo(23f,-4f,11f,5f)
        rLineTo(-14f,8f); rLineTo(18f,-4f); rLineTo(-29f,15f)
        rLineTo(10f,-2f); rLineTo(-23f,14f); rLineTo(19f,-5f)
        rLineTo(-31f,15f); rLineTo(7f,-1f); rLineTo(-21f,11f)
        // 与朱痕相交的边沿已经走完，沿末端的横坐标向下封口。
        lineTo(front - 42f,400f)
        lineTo(0f,400f)
        close()
    }

    fun print(scope: DrawScope, source: Float, firstFrame: Int?) {
        if (!SealCue.visible(source,firstFrame)) return
        val frame=SealCue.sample(source,firstFrame)
        val unit=SealCue.scale(scope.size.width,scope.size.height)
        scope.drawIntoCanvas {
            val canvas=it.nativeCanvas
            val save=canvas.save()
            canvas.translate((scope.size.width-720f*unit)/2,0f)
            canvas.scale(unit,unit)
            canvas.translate(0f,SealMotion.lift(frame))
            swipe(canvas,frame)
            for (stamp in SealMotion.stamps) {
                val k=SealMotion.starScale(frame,stamp)
                if(k<=0f) continue
                val step=canvas.save()
                canvas.translate(stamp.x,stamp.y)
                canvas.rotate(Math.toDegrees(stamp.angle.toDouble()).toFloat())
                canvas.scale(.5f*k,.5f*k)
                paint.alpha=(255*SealMotion.starAlpha(frame,stamp)).roundToInt()
                canvas.drawBitmap(SealBlocks.star,-90f,-90f,paint)
                canvas.restoreToCount(step)
            }
            // 版面预刻为双倍尺寸。文字逐个向右下压实，与五枚星分开计时。
            canvas.scale(.5f,.5f)
            for(i in left.indices) {
                val alpha=SealMotion.letterAlpha(frame,i)
                if (alpha<=0f) continue
                val p=SealMotion.letterOffset(frame,i)
                paint.alpha=(255*alpha).roundToInt()
                val x = 2f*(left[i]-10f*p)
                val y = 490f-28f*p
                // 重字直接沿用手绘原稿，连飞白、砂眼的位置也相同。
                if (ink == null || (i == 2 && dish[i] == '蛋')) {
                    canvas.drawBitmap(SealBlocks.letters[i], x, y, paint)
                } else {
                    val src = cells[i]
                    dest.set(x, y, x + src.width(), y + src.height())
                    canvas.drawBitmap(ink, src, dest, paint)
                }
            }
            canvas.restoreToCount(save)
        }
    }

    private fun swipe(canvas: Canvas, frame: Float) {
        val save=canvas.save()
        if (frame<549f) canvas.clipPath(leadingEdge(SealMotion.front(frame)))
        paint.alpha=255
        canvas.scale(.5f,.5f)
        canvas.drawBitmap(SealBlocks.swipe,110f,190f,paint)
        canvas.restoreToCount(save)
    }
}
