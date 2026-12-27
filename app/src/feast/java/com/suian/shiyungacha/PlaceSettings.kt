package com.suian.shiyungacha

import kotlin.math.*

/** 一席的坐标都以盘底为锚。杯口向上伸出，不让杯身的高度改变餐位。 */
internal class PlaceSettings(private val count: Int, height: Float) {
    data class Seat(val x: Float, val foot: Float, val width: Float, val caption: Float)
    val head=116f
    val tail=104f
    private val rows=(count+1)/2
    private val room=height-head-tail
    // 三键导航下 320×600dp 只余 594 设计单位。两排稍收盘径，不把最后一排的换菜键切掉。
    private val minStride=if(rows==2) 180f else 196f
    private val stride=if(rows==1) min(345f,room) else (room/rows).coerceIn(minStride,244f)
    // 实模中最高的杯子在端起时会伸到盘底上方 .80 个盘径。
    // 下方需 .37 盘径和菜名、按钮；给文字和按钮留出 64，避免端起时遮住上一行。
    private val slack=max(0f,room-stride*rows)
    private val top=head+slack*.43f
    private val normal=min(151f,(stride-64f)/1.17f)
    private val lead=when(count) {
        1 -> min(232f,(stride-64f)/1.17f)
        3 -> min(174f,(stride-64f+slack*.43f)/1.17f)
        else -> normal
    }
    private val firstFoot=max(top+stride*.46f,head+.8f*lead+4f)
    val limit=max(0f,stride*rows-room)
    private fun row(i: Int)=if(count==3) (i+1)/2 else i/2

    fun seat(i:Int,scroll:Float):Seat {
        val r=row(i)
        val solo=if(count==3) i==0 else count%2==1 && i==count-1
        val left=if(count==3)i==1 else i%2==0
        val x=if(solo)180f else if(left)93f else 267f
        val w=if(r==0) lead else normal
        val foot=firstFoot+r*stride-scroll
        return Seat(x,foot,w,foot+.37f*w+12f)
    }

    fun follow(i:Int)=(top+(row(i)+1)*stride-head-room+8f).coerceIn(0f,limit)
}
