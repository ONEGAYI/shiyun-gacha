package com.suian.shiyungacha

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** 星和题字按原片的轮廓、机位与显隐帧绘制。非茶叶蛋结果仍用可访问的动态菜名。 */
@Composable
internal fun PrizeLettering(dish:String, n:Float) {
    if(n<423f) return
    val context=LocalContext.current
    val marks=remember(context) {
        val data=context.assets.open("stage/lettering.bin").use { it.readBytes() }
        LetterMarks.decode(data).map { mark ->
            val path=Path().apply {
                fillType=PathFillType.EvenOdd
                for (ring in mark.outlines) {
                    moveTo(ring[0],ring[1])
                    for (i in 2 until ring.size step 2) lineTo(ring[i],ring[i+1])
                    close()
                }
            }
            mark.frame to path
        }
    }
    val egg=dish=="茶叶蛋"
    BoxWithConstraints(Modifier.fillMaxSize()) {
        Canvas(Modifier.fillMaxSize().semantics {
            if(n>=marks[4].first) contentDescription="五星"
            if(egg && n>=marks.last().first){
                text=androidx.compose.ui.text.AnnotatedString(dish)
                liveRegion=LiveRegionMode.Polite
            }
        }) {
            val k=size.height/1600f
            withTransform({
                translate((size.width-720f*k)*.5f,0f)
                scale(k,k,pivot=Offset.Zero)
            }) {
                marks.forEachIndexed { i,(frame,outline) ->
                    if (n>=frame && (i<5 || egg))
                        drawPath(outline,if(i<5) Color(0xffdc892a) else Color(0xff650800))
                }
            }
        }
        if(!egg && n>=marks.last().first) {
            val width=minOf(maxWidth,450.dp,maxHeight*.51f)
            val font=width.value*when {
                dish.length<=5 -> .151f
                dish.length<=10 -> .84f/dish.length
                else -> .074f
            }
            Box(Modifier.align(Alignment.TopCenter).padding(top=maxHeight*.199f)
                .fillMaxWidth(.94f).heightIn(min=width*.176f),contentAlignment=Alignment.Center){
                Text(dish,modifier=Modifier.semantics { liveRegion=LiveRegionMode.Polite },
                    textAlign=TextAlign.Center, maxLines=2, overflow=TextOverflow.Ellipsis,
                    style=TextStyle(color=Color(0xff650800),fontWeight=FontWeight.Bold,
                        fontSize=font.sp,lineHeight=(font*1.14f).sp,fontFamily=FontFamily.Serif,
                        shadow=Shadow(Color(0xEEFFEBCA),Offset.Zero,14f)))
            }
        }
    }
}
