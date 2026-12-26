package com.suian.shiyungacha

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** 木柱与垂灯是镜头和桌子之间的实体，不是一张擦除转场贴图。旋车截面第二通道编码材质带。 */
internal class Pavilion(private val gpu: Gpu) {
    companion object {
        const val BASE = -3.4f
        const val TOP = 4.1f
    }

    private val positions = ArrayList<Float>()
    private val st = ArrayList<Float>()
    private val indices = ArrayList<Short>()

    private fun turn(x: Float, z: Float, sides: Int, band: Int, vararg profile: Float) {
        val start = positions.size / 3
        val rows = profile.size / 2
        for (i in 0 until rows) {
            val y = profile[2*i]
            val r = profile[2*i+1]
            val v = (y-profile[0]) / (profile[profile.size-2]-profile[0])
            for (j in 0..sides) {
                val u = j.toFloat()/sides
                val a = u*2*PI + PI
                positions.add(x + r*sin(a).toFloat())
                positions.add(y)
                positions.add(z + r*cos(a).toFloat())
                st.add(u)
                st.add(band + .05f + .90f*v)
                if (i > 0 && j > 0) {
                    val k = start + i*(sides+1) + j
                    for (ix in intArrayOf(k,k-1,k-sides-1,k-sides-1,k-1,k-sides-2)) indices.add(ix.toShort())
                }
            }
        }
    }

    private fun finish(): Geometry {
        val mesh = gpu.shape(positions.toFloatArray(),indices.toShortArray(),st.toFloatArray())
        positions.clear(); indices.clear(); st.clear()
        return mesh
    }

    fun pillar(): Geometry {
        turn(0f,0f,16,0, BASE,.104f, .32f,.104f,.4f,.093f, 2.61f,.093f,2.67f,.104f,TOP,.104f)
        for (y in listOf(.42f,1.11f,2.39f,2.62f)) {
            turn(0f,0f,24,1,y,.092f, y+.009f,.099f, y+.05f,.099f, y+.059f,.092f)
            turn(0f,0f,24,1,y+.076f,.093f, y+.083f,.096f,y+.09f,.093f)
        }
        turn(0f,0f,20,4,1.205f,.094f,1.223f,.101f,1.545f,.101f,1.563f,.094f)
        return finish()
    }

    fun lantern(): Geometry {
        turn(0f,0f,12,3,.0f,.009f,1.84f,.009f)
        turn(0f,0f,32,1,-.194f,.085f,-.137f,.104f,-.124f,.117f,-.111f,.11f,-.091f,.068f,-.085f,.021f,0f,.018f)
        turn(0f,0f,64,2,-.83f,.09f,-.81f,.142f,-.76f,.191f,-.703f,.222f,
            -.61f,.245f,-.51f,.25f,-.402f,.245f,-.32f,.226f,-.255f,.197f,-.192f,.152f,-.148f,.09f)
        turn(0f,0f,32,1,-.90f,.011f,-.86f,.091f,-.841f,.091f,-.825f,.12f,-.803f,.112f)
        turn(0f,0f,24,1,-.24f,.185f,-.229f,.183f,-.216f,.18f)
        turn(0f,0f,24,1,-.797f,.161f,-.784f,.175f,-.778f,.174f)
        turn(0f,0f,12,3,-1.145f,.022f,-1.09f,.009f,-.891f,.009f)
        for (i in 0..2) {
            val p = -1.05f - i*.046f
            turn(0f,0f,16,if(i==1) 3 else 1,p,.008f,p+.02f,.027f,p+.037f,.012f)
        }
        turn(0f,0f,28,3,-1.495f,.052f,-1.25f,.031f,-1.151f,.02f,-1.131f,.034f,-1.10f,.014f)
        turn(0f,0f,16,1,-1.181f,.025f,-1.163f,.03f,-1.145f,.026f)
        return finish()
    }
}
