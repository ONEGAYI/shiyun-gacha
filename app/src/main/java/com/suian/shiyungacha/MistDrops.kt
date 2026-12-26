package com.suian.shiyungacha

import com.google.android.filament.Scene
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** 固定空间点随摄影机运动掠过，四个角由顶点着色器按快门速度展开。 */
internal class MistDrops(gpu:Gpu,scene:Scene) {
    private val paint=gpu.instance("drift")
    private val cloud:Node
    init {
        val src=ByteBuffer.wrap(gpu.bytes("stage/drift.bin")).order(ByteOrder.LITTLE_ENDIAN)
        require(src.remaining()%16==0)
        val count=src.remaining()/16
        val xyz=FloatArray(count*12)
        val corners=FloatArray(count*8)
        val faces=ShortArray(count*6)
        val shape=intArrayOf(0,1,2,0,2,3)
        for (i in 0 until count) {
            val x=src.float;val y=src.float;val z=src.float;val size=1f+src.float
            for(v in 0..3) {
                val index=i*4+v
                xyz[index*3]=x;xyz[index*3+1]=y;xyz[index*3+2]=z
                corners[index*2]=if(v==0 || v==3) -1f else 1f
                corners[index*2+1]=if(v<2) -size else size
            }
            for (k in 0..5) faces[6*i+k]=(i*4+shape[k]).toShort()
        }
        cloud=gpu.node(scene,gpu.shape(xyz,faces,corners),paint,3,false)
    }

    fun sample(n:Float,scale:Float,film:FilmSample) {
        val live=n>109f && n<230f
        cloud.show(live)
        if(!live) return
        val p=film.pose
        paint.setParameter("lens",p[12],scale,.64f/film.lens[2],film.rush)
        paint.setParameter("eye",p[0],p[1],p[2])
        paint.setParameter("right",p[3],p[4],p[5])
        paint.setParameter("up",p[6],p[7],p[8])
        paint.setParameter("front",-p[9],-p[10],-p[11])
        val weight=weatherWeight(n,film.rush)
        paint.setParameter("strength",weight)
        for (i in 0..2) {
            val row=film.viewMotion.rows[i]
            val name=if(i==0) "viewX" else if(i==1) "viewY" else "viewZ"
            paint.setParameter(name,row[0],row[1],row[2],row[3])
        }
    }
}

/** 只让近处的水滴在追过流星时抓住逆光，不改变它们的世界坐标。 */
internal fun weatherWeight(n:Float,rush:Float):Float {
    val overtake=smooth(171f,187f,n)*smooth(209f,194f,n)
    return smooth(109f,134f,n)*smooth(230f,204f,n)*(.18f+.48f*rush+.32f*overtake)
}

internal fun smooth(a:Float,b:Float,value:Float):Float {
    val t=((value-a)/(b-a)).coerceIn(0f,1f)
    return t*t*(3-2*t)
}
