package com.suian.shiyungacha

import kotlin.math.max
import kotlin.math.min
import kotlin.math.sqrt

/** 每一行是归一化视线 (x,y,1) 与逆深度的线性式。片元依自身深度求位移，不在全屏统一拉丝。 */
internal class Exposure {
    val rows = Array(3) { FloatArray(4) }

    fun set(a: FloatArray,c: FloatArray,b: FloatArray,amount: Float,actor: Int = -1) {
        for (i in 0..2) {
            val v=rows[i]
            v.fill(0f)
            accumulate(i,a,c,actor,-amount)
            accumulate(i,b,c,actor, amount)
            if (i<2) v[i]+=(b[12]-a[12])*amount
        }
    }

    /** 将同一个世界点投到快门两端。飞盖、蛋和食签用两端的模型矩阵还原这个点的位置。 */
    private fun accumulate(i:Int, side:FloatArray, c:FloatArray, actor:Int, amount:Float) {
        val j=3+i*3
        val sign=if (i==2) -1f else 1f
        val rx=sign*side[j]; val ry=sign*side[j+1]; val rz=sign*side[j+2]
        var x=rx; var y=ry; var z=rz
        var w=rx*(c[0]-side[0])+ry*(c[1]-side[1])+rz*(c[2]-side[2])
        if (actor>=0) {
            // 蛋滚动时按世界竖轴受压，局部三轴不再正交。用对偶基还原模型坐标。
            x=0f; y=0f; z=0f
            for (k in 0..2) {
                val o=actor+4*k
                val a=actor+4*((k+1)%3)
                val b=actor+4*((k+2)%3)
                val nx=c[a+1]*c[b+2]-c[a+2]*c[b+1]
                val ny=c[a+2]*c[b]-c[a]*c[b+2]
                val nz=c[a]*c[b+1]-c[a+1]*c[b]
                val d=(rx*side[o]+ry*side[o+1]+rz*side[o+2]) /
                    (c[o]*nx+c[o+1]*ny+c[o+2]*nz)
                x+=d*nx; y+=d*ny; z+=d*nz
            }
            val o=actor+12
            w=x*(c[0]-c[o])+y*(c[1]-c[o+1])+z*(c[2]-c[o+2])+
                rx*(side[o]-side[0])+ry*(side[o+1]-side[1])+rz*(side[o+2]-side[2])
        }
        val v=rows[i]
        val s=c[12]*amount
        v[0]+=(x*c[3]+y*c[4]+z*c[5])*s
        v[1]+=(x*c[6]+y*c[7]+z*c[8])*s
        v[2]-=(x*c[9]+y*c[10]+z*c[11])*s
        v[3]+=w*s
    }
}

/** 正式试演保留亮场切镜；分镜的摄影轨道跨过原切点，快门也连续取样。 */
internal class FilmSample(board:ByteArray?=null,show:BreakfastShow=BreakfastShow.FAMILY,load:(String)->ByteArray) {
    private val travel = board?.let { Rail(it,0,284,47) }
    private val row = FloatArray(47)
    private val flight = Rail(load("rail.bin"))
    private val beams = Rail(load("shutter.bin"),0,249,4)
    private val lead = Rail(load("acting/lead.bin"),87,239,32)
    private val play = Rail(load("acting/acting.bin"),240,471,Rail.ACTING)
    private val glass = Rail(load("optics.bin"),0,471,3)
    private val reveal = HeroShot(play)
    private val morning = show==BreakfastShow.MORNING
    private val serving = if (morning) TableAct(play) else null

    val pose = FloatArray(Rail.ACTING)
    val track = FloatArray(Rail.STRIDE)
    val lens = FloatArray(3)
    val shutterStar = FloatArray(4)
    val viewMotion = Exposure()
    val objectMotion = Exposure()
    var rush=0f
        private set
    val actor = FloatArray(4)
    val plane = FloatArray(4)
    private val leadPose = FloatArray(32)
    private val early = FloatArray(Rail.ACTING)
    private val late = FloatArray(Rail.ACTING)

    private fun sample(n:Float,out:FloatArray) {
        if (n>=240f) {
            // 送餐以前先收住回滚；旧轨的第一道回摆在 n431 才经过碟心。
            val rest=if(morning) 5.25f*smooth(411f,426f,n)*smooth(446f,426f,n) else 0f
            play.sample(n+rest,out)
        } else {
            if (travel==null) flight.sample(n,out)
            lead.sample(n,leadPose)
            leadPose.copyInto(out,13)
        }
        // 星的位置、相机三轴、曝光两端与光圈来自同一行。演员仍取自实景的表演表。
        if (travel!=null && n<=284f) {
            travel.sample(n,row)
            row.copyInto(out,0,0,13)
            if (out===pose) {
                row.copyInto(track,0,0,40)
                row.copyInto(shutterStar,0,40,44)
                row.copyInto(lens,0,44,47)
            }
        }
    }

    fun at(n:Float,egg:Boolean,hero:Boolean=false,aspect:Float=.45f) {
        val frame=when {
            travel!=null || !hero || n<=251f || n>=252f -> n
            n<251.5f -> 251f
            else -> 252f
        }
        expose(frame,egg,hero,aspect)
    }

    private fun act(n:Float,p:FloatArray,egg:Boolean,aspect:Float) {
        reveal.pose(min(n,471f),p,egg,aspect)
        serving?.pose(n,p)
        if (travel!=null) LidAct.pose(n,p,aspect,morning)
    }

    private fun expose(n:Float,egg:Boolean,hero:Boolean,aspect:Float) {
        if (travel==null || n>284f) {
            flight.sample(n,track)
            glass.sample(n,lens)
            if (n<250f) beams.sample(n,shutterStar)
        }
        sample(n,pose)
        val lid=n>=159f && (if (travel!=null) LidAct.visible(n) else n<=374f)
        // 画底再探头时重新启用近景物体的速度包围；蛋和碟继续停在原位。
        val dish=n>=378f && n<=(if(morning) 470f else if(hero) 455f else 425f)
        val peek=lid && n>=494f
        val start=max(n-1f,when {
            peek -> 494f
            dish -> 378f
            hero && n>=288f -> 288f
            travel==null && n>=252f -> 252f
            else -> 0f
        })
        val end=when {
            peek -> min(n+1f,542f)
            travel!=null && lid -> min(n+1f,374f)
            travel!=null -> n+1f
            else -> min(n+1f,when { n<252f -> 251f; lid -> 374f; else -> 471f })
        }
        sample(start,early)
        sample(end,late)
        if (hero) {
            act(start,early,egg,aspect)
            act(n,pose,egg,aspect)
            act(end,late,egg,aspect)
            reveal.focus(min(n,471f),pose,egg,lens)
            serving?.focus(n,lens)
            if (travel!=null) LidAct.focus(n,pose,lens)
        }
        rush=smooth(.22f,.58f,(early[1]-late[1])/(.232387312f*max(.001f,end-start)))
        val strength = lens[2]/max(.001f,end-start)
        viewMotion.set(early,pose,late,strength)
        if(!lid && !dish){
            actor[3]=0f
            return
        }
        val obj=if(lid) 29 else if(egg) 61 else 77
        objectMotion.set(early,pose,late,strength,obj)
        // 在相机空间限定物体包围柱，避免把远处茶楼或近处桌面拖成笼盖的速度。
        val p=pose
        val scale=if(peek) sqrt(p[33]*p[33]+p[34]*p[34]+p[35]*p[35]) else 1f
        val h=when { !lid -> 0f; hero -> 1.045f; else -> 1.084f }
        val x=p[obj+12]+h*p[obj+4]-p[0]
        val y=p[obj+13]+h*p[obj+5]-p[1]
        val z=p[obj+14]+h*p[obj+6]-p[2]
        for (i in 0..2) {
            val j=3+3*i
            val sign=if (i==2) -1f else 1f
            actor[i]=(x*p[j]+y*p[j+1]+z*p[j+2])*sign
            plane[i]=(p[obj+4]*p[j]+p[obj+5]*p[j+1]+p[obj+6]*p[j+2])*sign/scale
        }
        actor[3]=when { lid -> 1.08f*scale; hero -> .28f; else -> .24f }
        plane[3]=when {
            lid && hero -> .212f*scale
            lid -> .178f
            hero -> .28f
            else -> .25f
        }
    }
}
