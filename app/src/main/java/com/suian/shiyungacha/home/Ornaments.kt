package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.*
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*

internal val Night = Color(0xFF0C2026)
internal val Gold = Color(0xFFFFE5AE)
internal val Vermilion = Color(0xFFA32313)
internal val Ink = Color(0xFF311E12)
internal val Ochre = Color(0xFF704631)

@Composable
internal fun LacquerButton(label: String, compact: Boolean, click: () -> Unit) =
    LacquerButton(label, compact, true, click)

@Composable
internal fun LacquerButton(label: String, compact: Boolean, enabled: Boolean, click: () -> Unit) {
    val shape = RoundedCornerShape(20.dp)
    BoxWithConstraints(
        Modifier.padding(horizontal = 5.dp).fillMaxWidth().height(if (compact) 59.dp else 70.dp)
            .alpha(if (enabled) 1f else .65f)
            .shadow(7.dp, shape).clip(shape)
            .background(Brush.verticalGradient(listOf(
                Color(0xFFCF391D), Color(0xFFAD1F0C), Color(0xFF7F1005))))
            .border(2.dp, Brush.verticalGradient(listOf(Gold, Color(0xFFD88932))), shape)
            .clickable(enabled = enabled, role = Role.Button, onClick = click),
        contentAlignment = Alignment.Center
    ) {
        val scale = if (label.length <= 2) .18f else .103f
        val fontSize = (maxWidth.value * scale).coerceAtMost(if (compact) 29f else 34f)
        Canvas(Modifier.fillMaxSize().padding(horizontal = 14.dp)) {
            val width = size.width * .14f
            fun DrawScope.cloud() {
                translate(0f, size.height * .51f) {
                    scale(width / 44f, width / 44f, Offset.Zero) {
                        drawPath(Path().apply {
                            moveTo(44f, 13f)
                            cubicTo(31f, 8f, 22f, 25f, 11f, 14f)
                            cubicTo(5f, 5f, 22f, 2f, 17f, 10f)
                            moveTo(10f, 16f)
                            cubicTo(-1f, 19f, -2f, 3f, 8f, 5f)
                            cubicTo(9f, -1f, 19f, -2f, 20f, 4f)
                            cubicTo(29f, 1f, 29f, 13f, 21f, 10f)
                        }, Color(0xFFEFB966), style = Stroke(2f, cap = StrokeCap.Round))
                    }
                }
            }
            cloud()
            scale(-1f, 1f) { cloud() }
        }
        Text(label, maxLines = 1, style = TextStyle(
            color = Color(0xFFFFEDC1), fontFamily = FontFamily.Serif, fontWeight = FontWeight.Bold,
            fontSize = fontSize.sp, shadow = Shadow(Color(0xFF661607), Offset(0f, 4f), 3f)))
    }
}

internal enum class Symbol { Pen, Journal, Gear, Again, Down, Close, Sunrise, Sun, Moon, Check, More }

@Composable
internal fun Mark(symbol: Symbol, tint: Color, side: Dp) {
    Canvas(Modifier.size(side)) {
        scale(size.width / 32f, size.height / 32f, Offset.Zero) {
            val pen = Stroke(width = 2.25f, cap = StrokeCap.Round, join = StrokeJoin.Round)
            val c = Offset(16f, 16f)
            fun line(x1: Float, y1: Float, x2: Float, y2: Float) =
                drawLine(tint, Offset(x1, y1), Offset(x2, y2), pen.width, StrokeCap.Round)
            fun path(body: Path.() -> Unit) = drawPath(Path().apply(body), tint, style = pen)
            when (symbol) {
                Symbol.Pen -> {
                    path {
                        moveTo(2f, 30f); lineTo(4f, 22f); lineTo(23f, 3f)
                        quadraticTo(25f, 1f, 29f, 6f); lineTo(29f, 9f)
                        lineTo(10f, 28f); close()
                    }
                    line(20f, 6f, 26f, 12f); line(4f, 22f, 10f, 28f)
                }
                Symbol.Journal -> {
                    path {
                        moveTo(8f, 3f); lineTo(27f, 3f); lineTo(27f, 29f)
                        lineTo(8f, 29f); quadraticTo(5f, 29f, 5f, 26f)
                        lineTo(5f, 6f); quadraticTo(5f, 3f, 8f, 3f)
                    }
                    line(10f, 4f, 10f, 28f)
                    line(15f, 9f, 22f, 9f); line(15f, 14f, 20f, 14f)
                }
                Symbol.Gear -> {
                    drawCircle(tint, 4.5f, c, style = pen)
                    repeat(8) { i ->
                        rotate(i * 45f, c) {
                            path {
                                moveTo(11.98f, 6.3f); lineTo(13f, 5.5f)
                                lineTo(14f, 2f); lineTo(18f, 2f)
                                lineTo(19f, 5.5f); lineTo(20.02f, 6.3f)
                            }
                        }
                    }
                }
                Symbol.Down -> path { moveTo(2f, 10f); lineTo(16f, 24f); lineTo(30f, 10f) }
                Symbol.Again -> repeat(2) { i ->
                    rotate(i * 180f, c) {
                        drawArc(tint, 188f, 147f, false, Offset(3f, 3f), Size(26f, 26f), style = pen)
                        path { moveTo(28f, 3f); lineTo(28f, 11f); lineTo(20f, 11f) }
                    }
                }
                Symbol.Close -> {
                    line(6f, 6f, 26f, 26f); line(6f, 26f, 26f, 6f)
                }
                Symbol.Sun -> {
                    drawCircle(tint, 8f, c, style = pen)
                    repeat(8) { rotate(45f * it, c) { line(16f, 1f, 16f, 4f) } }
                }
                Symbol.Sunrise -> {
                    drawArc(tint, 180f, 180f, false, Offset(9f, 12f), Size(14f, 14f), style = pen)
                    repeat(5) { rotate((it - 2) * 36f, Offset(16f, 19f)) { line(16f, 5f, 16f, 8f) } }
                    line(1f, 19f, 31f, 19f); line(5f, 23f, 26f, 23f); line(9f, 27f, 18f, 27f)
                }
                Symbol.Moon -> {
                    path {
                        moveTo(17f, 2f); cubicTo(-3f, 3f, 0f, 33f, 19f, 29f)
                        quadraticTo(26f, 28f, 29f, 22f)
                        cubicTo(16f, 26f, 8f, 10f, 17f, 2f)
                    }
                    line(25f, 5f, 25f, 13f); line(21f, 9f, 29f, 9f)
                }
                Symbol.Check -> {
                    drawCircle(Vermilion, 15f, c)
                    path { moveTo(8f, 16f); lineTo(14f, 22f); lineTo(24f, 11f) }
                }
                Symbol.More -> repeat(3) { drawCircle(tint, 2.25f, Offset(5f + 11f * it, 16f)) }
            }
        }
    }
}
