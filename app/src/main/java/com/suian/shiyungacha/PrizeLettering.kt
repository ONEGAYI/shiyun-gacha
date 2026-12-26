package com.suian.shiyungacha

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.*
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineBreak
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.sp

private val DieInk = Color(0xFF29150F)
private val Light = Color(0xFFFFF4BE)
private val Rim = Stroke(3f, join = StrokeJoin.Round)
private val Shade = Shadow(Color(0xDF0B1014), Offset(0f, 2f), 5f)

private fun gold(height: Float) = Brush.verticalGradient(
    0f to Light, .32f to Color(0xFFFFDD83), .49f to Color(0xFFFFF6CA),
    .56f to Color(0xFFE4A24A), .84f to Color(0xFFFFCC69), 1f to Light,
    endY = height
)

/** 从母版的尖角向星心折出交替明暗面，保留每一枚星的轮廓与弧形排列。 */
private class Die(mark: LetterMarks) {
    val cue = mark.frame
    val path = Path().apply {
        fillType = PathFillType.EvenOdd
        for (ring in mark.outlines) {
            moveTo(ring[0], ring[1])
            for (i in 2 until ring.size step 2) lineTo(ring[i], ring[i + 1])
            close()
        }
    }
    val box = path.getBounds()
    val face = gold(box.height)
    val facets = mark.outlines.singleOrNull()?.takeIf { it.size == 20 }?.let { ring ->
        Path().apply {
            for (i in ring.indices step 4) {
                moveTo(box.center.x, box.center.y)
                lineTo(ring[i], ring[i + 1])
                lineTo(ring[i + 2], ring[i + 3])
                close()
            }
        }
    }
    init {
        path.translate(-box.topLeft)
        facets?.translate(-box.topLeft)
    }
}

private fun DrawScope.strike(die: Die, n: Float) {
    translate(0f, 2f) {
        drawPath(die.path, DieInk, style = Rim)
        drawPath(die.path, Color(0xFF85400D))
    }
    drawPath(die.path, DieInk, style = Rim)
    translate(0f, -1f) { drawPath(die.path, Light) }
    drawPath(die.path, die.face)
    die.facets?.let { drawPath(it, Color(0x553F1801)) }
    val flash = (1f - (n - die.cue) / 7f).coerceIn(0f, 1f)
    if (flash > 0f) drawPath(die.path, Light, alpha = flash * .8f)
}

// 与矢量母版共用坐标。用排版引擎实测整串和均衡折行，不截取 UTF-16 或拆分组合字。
private fun TextMeasurer.typeset(name: String, layout: PrizeLayout): TextLayoutResult {
    val style = TextStyle(fontSize = 100.sp, fontFamily = FontFamily.Serif,
        fontWeight = FontWeight.Bold, textAlign = TextAlign.Center, lineBreak = LineBreak.Heading)
    fun set(width: Int) = measure(name, style, density = Density(1f), constraints = Constraints(maxWidth = width))
    fun scale(text: TextLayoutResult) = layout.fit(text.size.width.toFloat(), text.size.height.toFloat())
    val single = set(Constraints.Infinity)
    if (single.size.width < 900) return single
    val folded = set(single.size.width * 3 / 5)
    return if (scale(folded) > scale(single)) folded else single
}

/** 手机上的图层和逐格取景共用相同矢量字模与排版，不另外烧制一套片尾。 */
internal class PrizePlate(val title:Int,val stars:Int,val press:DrawScope.(Float,Int?)->Unit)

@Composable
internal fun rememberPrizePlate(dish:String,w:Int,h:Int, ink:ImageBitmap?=null): PrizePlate {
    if (SealCue.matches(dish, ink!=null)) {
        return remember {
            val printer=SealPrinter()
            PrizePlate(title=456,stars=452) { source,frame -> printer.print(this,source,frame) }
        }
    }
    val context = LocalContext.current
    val dies = remember(context) {
        val data = context.assets.open("stage/lettering.bin").use { it.readBytes() }
        LetterMarks.decode(data).map(::Die)
    }
    val word = dies.last()
    val measurer = rememberTextMeasurer()
    val unit = minOf(w / 720f, h / 1280f)
    val height = h / unit
    val layout = remember(height) { PrizeLayout(height) }
    val custom = remember(measurer, dish, layout, ink) {
        if (dish == "茶叶蛋" || ink!=null) null else measurer.typeset(dish, layout)
    }
    val face = remember(custom) { custom?.let { gold(it.size.height.toFloat()) } }
    return remember(dies,custom,layout,unit,face,ink) {
        PrizePlate(word.cue,dies[4].cue) { n, _ ->
            val revealed = n >= word.cue
            withTransform({
                translate(size.width / 2, 0f)
                scale(unit, unit, Offset.Zero)
            }) {
                for (i in 0..4) {
                    val star = dies[i]
                    val k = impression(n, star.cue) * 1.24f
                    if (k == 0f) continue
                    val at = (star.box.center - dies[2].box.center) * 1.24f
                    withTransform({
                        translate(at.x, layout.starY + at.y)
                        scale(k, k, Offset.Zero)
                        translate(-star.box.width / 2, -star.box.height / 2)
                    }) { strike(star, n) }
                }
                if (revealed && ink!=null) {
                    // 固定片名与茶叶蛋采用同一字号和弹性，整幅字版含四倍采样的留边。
                    val k=layout.fit(ink.width/4f,ink.height/4f)*impression(n,word.cue)/4f
                    withTransform({
                        translate(0f,layout.titleY)
                        scale(k,k,Offset.Zero)
                        translate(-ink.width/2f,-ink.height/2f)
                    }) { drawImage(ink,srcOffset=androidx.compose.ui.unit.IntOffset.Zero,
                        srcSize=androidx.compose.ui.unit.IntSize(ink.width,ink.height),filterQuality=FilterQuality.High) }
                } else if (revealed) {
                    val w = custom?.size?.width?.toFloat() ?: word.box.width
                    val h = custom?.size?.height?.toFloat() ?: word.box.height
                    val k = layout.fit(w, h) * impression(n, word.cue)
                    withTransform({
                        translate(0f, layout.titleY)
                        scale(k, k, Offset.Zero)
                        translate(-w / 2, -h / 2)
                    }) {
                        if (custom == null || face == null) strike(word, n)
                        else {
                            drawText(custom, DieInk, Offset(0f, 2f), shadow = Shade, drawStyle = Stroke(6f))
                            drawText(custom, Light, Offset(0f, -1.5f), drawStyle = Fill)
                            drawText(custom, face, drawStyle = Fill)
                        }
                    }
                }
            }
        }
    }
}

@Composable
internal fun PrizeLettering(dish: String, n: Float, ink:ImageBitmap?=null, firstFrame:Int?=null) {
    if (n < 420f) return
    BoxWithConstraints(Modifier.fillMaxSize()) {
        if (constraints.maxWidth <= 0 || constraints.maxHeight <= 0) return@BoxWithConstraints
        val plate = rememberPrizePlate(dish,constraints.maxWidth,constraints.maxHeight,ink)
        Canvas(Modifier.fillMaxWidth().fillMaxHeight(.33f).semantics {
            if (n >= plate.title) {
                text = AnnotatedString(dish)
                stateDescription = "五星"
                liveRegion = LiveRegionMode.Polite
            } else if (n >= plate.stars) {
                contentDescription = "五星"
            }
        }) { plate.press(this,n,firstFrame) }
    }
}
