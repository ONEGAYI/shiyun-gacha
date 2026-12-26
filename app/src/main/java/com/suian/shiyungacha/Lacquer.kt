package com.suian.shiyungacha

import kotlin.math.cos
import kotlin.math.sin

/** 720×1600 镜头里的双筷。0、1 为筷尖 (x,y,视深,半径)，2 为两杆朝向，
 * 3 为显隐、弯曲、快门、明暗，4 为接触影、反光及掠水参数。 */
internal class Lacquer {
    val rows=Array(5) { FloatArray(4) }
    private val point=FloatArray(3)

    private fun put(i:Int,x:Float,y:Float,z:Float,w:Float) {
        val r=rows[i]
        r[0]=x; r[1]=y; r[2]=z; r[3]=w
    }

    // 筐梁前后一根，尖端按局部切线分开。角度从画面正上方向右为正。
    private fun pair(x:Float,y:Float,z:Float,r:Float,angle:Float,spread:Float,
                     half:Float,dz:Float,tilt:Float=angle) {
        val dx=half*cos(tilt)
        val dy=half*sin(tilt)
        put(0,x-dx,y-dy,z+dz,r)
        put(1,x+dx,y+dy,z-dz,r)
        put(2,sin(angle-spread),-cos(angle-spread),sin(angle+spread),-cos(angle+spread))
        rows[3][0]=1f
    }

    private fun ease(n:Float,from:Float,to:Float):Float {
        val t=((n-from)/(to-from)).coerceIn(0f,1f)
        return t*t*(3f-2f*t)
    }

    // 先冲着蛋张口，横越蛋顶后才下压。两尖各锁住右后沿一个点，停六格后随盘走。
    private fun serve(n:Float,p:FloatArray) {
        val enter=1f-ease(n,390f,407f)
        val pass=ease(n,408f,417f)
        val lower=ease(n,414f,420f)
        val lift=ease(n,463f,472f)
        val out=ease(n,466f,488f)
        val press=ease(n,426f,432f)-ease(n,451f,462f)
        // 沿半径 .456 的圆弧错开 10°（35° 与 25°），盘沿最高点 .069。
        for (i in 0..1) {
            val side=if (i==0) -1f else 1f
            val x=.02f+.374f*pass+1.45f*enter+.94f*out
            val half=.157f-.137f*pass+.021f*lift
            Sensor.project(p,2,x+side*half,
                .54f-.459f*lower+.63f*enter+.15f*lift+.54f*out-side*.04f*(1f-pass),
                (-.227f+.0345f*side)*pass,point)
            put(i,point[0],point[1],point[2],.021f*p[12]/point[2])
            val angle=.65f-.13f*pass-.08f*press+.22f*lift+side*(.086f*pass-.048f)
            rows[2][2*i]=sin(angle)
            rows[2][2*i+1]=-cos(angle)
        }
        rows[3][0]=1f
        rows[3][1]=-.42f*press
        rows[3][2]=6f*(enter*(1f-enter)+out*(1f-out))+9f*lower*(1f-lower)
        rows[4][0]=lower-lift
        rows[4][1]=ease(n,417f,420f)-ease(n,420f,425f)
    }

    // 与 Sensor 相同的投影；这里的锚点已经是世界坐标，不继承盘的矩阵。
    private fun project(p:FloatArray,x:Float,y:Float,z:Float) {
        fun dot(i:Int)=(x-p[0])*p[i]+(y-p[1])*p[i+1]+(z-p[2])*p[i+2]
        point[2]=-dot(9)
        val k=p[12]/point[2].coerceAtLeast(.025f)
        point[0]=360f+k*dot(3)
        point[1]=800f-k*dot(6)
    }

    private fun dive(n:Float,p:FloatArray,track:FloatArray) {
        val chase=ease(n,174f,198f)
        val brake=ease(n,209f,219f)-ease(n,219f,230f)
        val tuck=ease(n,212f,230f)
        val touch=ease(n,228f,240f)
        val hook=ease(n,240f,247f)
        val slip=ease(n,249f,254f)
        val out=ease(n,250f,264f)
        val emerge=1f-ease(n,92f,109f)
        val pinch=ease(n,232f,241f)

        // 云后沿用原摄影坐标。到近岸才把末端的约束换成提梁本身，不能在换轨时回看旧帧。
        var x=0f; var y=0f; var depth=0f
        if (n<240f) {
            project(p,track[13],track[14],track[15])
            depth=point[2]
            x=track[16]+72f*emerge
            y=track[17]-146f*emerge+brake*80f
            if (n in 130f..192f) {
                project(p,track[13],0f,track[15])
                rows[4][2]=point[0]; rows[4][3]=point[1]
            }
        }
        if (n>228f) {
            Sensor.project(p,1,-.00661f,1.20548f,.0022f,point)
            depth+=(point[2]-depth)*touch
            x+=(point[0]-x)*touch
            y+=(point[1]-y)*touch
        }
        x+=out*564f
        y-=out*770f
        val r=(.0205f*p[12]/depth.coerceAtLeast(.025f)).coerceIn(8.4f,34f)+3f*emerge
        val angle=.46f-.17f*tuck+.10f*brake+.38f*hook-.23f*slip
        val gap=r*(1.47f+.89f*(tuck-pinch)-.26f*pinch+1.42f*slip)
        pair(x,y,depth,r,angle,.052f-.073f*slip,gap,.032f,.77f*angle)
        val load=ease(n,238f,243f)-ease(n,243f,252f)
        put(3,ease(n,93f,104f),.81f*brake-.64f*load+.58f*slip,
            4f*emerge+2f*(chase-tuck)+12f*out*(1f-out),1f-ease(n,177f,222f))
        rows[4][0]=ease(n,227f,240f)-ease(n,250f,253f)
        rows[4][1]=ease(n,238f,241f)-ease(n,242f,248f)
    }

    fun at(n:Float,p:FloatArray,track:FloatArray) {
        for (row in rows) row.fill(0f)
        when {
            n in 91f..264f -> dive(n,p,track)
            n in 390f..488f -> serve(n,p)
        }
    }
}
