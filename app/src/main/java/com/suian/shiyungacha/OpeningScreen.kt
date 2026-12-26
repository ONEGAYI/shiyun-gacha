package com.suian.shiyungacha

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.unit.dp
import kotlin.math.*

/** 首次开窗。门扇在 3D 首个缓冲区到达后才分开，不拦截输入，也不参与任何换摊。 */
@Composable
internal fun OpeningScreen(ready: Boolean) {
    val opened = remember { Animatable(if(ready) 1f else 0f) }
    LaunchedEffect(ready) {
        if (ready && opened.value<1f) {
            withFrameNanos { }
            opened.animateTo(1f, tween(325, easing=CubicBezierEasing(.31f,0f,.23f,1f)))
        }
    }
    if (opened.value>=1f) return
    Canvas(Modifier.fillMaxSize().graphicsLayer { compositingStrategy=CompositingStrategy.Offscreen }) {
        val progress = opened.value
        val cx = size.width*.5f
        val cy = size.height*.489f
        val pivot = Offset(cx,cy)
        val radius = min(size.width*.18f,87.dp.toPx())
        val brass = Color(0xFFF4C784)
        val stroke = 1.dp.toPx()
        for (side in listOf(-1f,1f)) {
            translate(left=side*progress*(cx+stroke*3)) {
                clipRect(if(side<0f) 0f else cx-stroke,0f,if(side<0f) cx+stroke else size.width,size.height) {
                    drawRect(Brush.radialGradient(listOf(Color(0xFF345E62),Color(0xFF112F3D),
                        Color(0xFF071922)),pivot,size.height*.56f))
                    val edge=cx + side*stroke*2.5f
                    drawLine(brass.copy(.61f),Offset(edge,0f),Offset(edge,size.height),stroke)
                    for(i in 1..4){
                        val x=edge+side*(radius+(cx-radius)*i/5f)
                        drawLine(brass.copy(.072f),Offset(x,0f),Offset(x,size.height),stroke)
                    }
                    for(i in 0..3) {
                        val y=cy+radius*(.11f+.1f*i)
                        val wave=Path().apply {
                            moveTo(cx,y)
                            cubicTo(cx+side*radius*1.08f,y+radius*.3f,
                                cx+side*radius*1.21f,y-radius*.6f,cx+side*radius*1.62f,y-radius*.5f)
                            cubicTo(cx+side*radius*1.96f,y-radius*.37f,
                                cx+side*radius*1.67f,y+radius*.074f,cx+side*3.6f*radius,y-radius*.05f)
                        }
                        drawPath(wave,brass.copy(.32f),style=Stroke(stroke*.68f))
                    }
                    drawCircle(Color(0xFF103340),radius,pivot)
                    drawCircle(brass.copy(.84f),radius,pivot,style=Stroke(stroke*1.4f))
                    drawCircle(brass.copy(.46f),radius*.92f,pivot,style=Stroke(stroke*.64f))
                    val star=Path()
                    for(i in 0..7){
                        val r=if(i%2==0) radius*.605f else radius*.143f
                        val a=i*PI/4
                        val x=cx+r*cos(a).toFloat()
                        val y=cy+r*sin(a).toFloat()
                        if(i==0)star.moveTo(x,y) else star.lineTo(x,y)
                    }
                    star.close()
                    drawPath(star,Brush.verticalGradient(listOf(Color(0xFFFFF2CC),brass),
                        cy-radius*.57f,cy+radius*.57f))
                    drawCircle(Color(0xFFB1371D),radius*.087f,pivot)
                }
            }
        }
    }
}
