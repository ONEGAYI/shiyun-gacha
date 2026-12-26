package com.suian.shiyungacha

import kotlin.math.cos
import kotlin.math.sin

/** 720×1600 镜头里的双筷。0、1 为筷尖 (x,y,视深,半径)，2 为两杆朝向，
 * 3 为显隐、弯曲、快门、明暗，4 为葱圈 (x,y,半径,扁率)，5 为接触影、反光及掠水参数。 */
internal class Lacquer {
    val rows=Array(6) { FloatArray(4) }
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
        rows[5][0]=lower-lift
        rows[5][1]=ease(n,417f,420f)-ease(n,420f,425f)
    }

    // 笼盖在前，两根筷子藏在盖后。扑空前四格完全不动，回弹时才夹紧。
    private fun steal(n:Float) {
        val sneak=ease(n,516f,524f)
        val open=ease(n,519f,524f)
        val kick=ease(n,528f,530f)
        val snap=ease(n,529f,531f)
        val recoil=ease(n,531f,534f)
        val flee=ease(n,534f,541f)
        val gap=30f+56f*open-67f*snap+9f*recoil
        pair(604f-202f*sneak+118f*kick+32f*recoil+240f*flee,
            1670f-496f*sneak-32f*kick+52f*recoil+520f*flee,1.67f,17.5f,
            2.74f-.10f*sneak+.23f*kick-.25f*recoil,.09f*open-.17f*snap,gap,.05f,-.29f+.63f*kick)
        rows[3][1]=.85f*(kick-recoil)
        rows[3][2]=8f*sneak*(1f-sneak)+16f*kick*(1f-kick)+18f*flee*(1f-flee)
        rows[5][1]=kick-recoil
    }

    // 葱圈顶面从 1.120 上方自由落下；420 时同位置交给碗内的真实网格。
    private fun garnish(n:Float,p:FloatArray) {
        val glide=1f-ease(n,378f,406f)
        val settle=1f-ease(n,401f,412f)
        val open=ease(n,414f,419f)
        val lift=ease(n,420f,446f)
        val away=glide+lift
        val height=1.120f+.249f+.042f*settle+1.08f*away
        val x=1.68f*glide+1.06f*lift
        project(p,x,height,0f)
        val scale=p[12]/point[2]
        val radius=.021f*scale
        val angle=.77f-.39f*(1f-glide)+.48f*lift
        pair(point[0],point[1],point[2],radius,angle,-.027f-.03f*open,
            (.089f+.063f*open)*scale,.012f,.12f+.48f*away)
        rows[3][2]=4f*away*(1f-away)
        if (n<420f) {
            val t=((n-414f)/6f).coerceAtLeast(0f)
            project(p,x,height-.249f*t*t,0f)
            put(4,point[0],point[1],.072f*p[12]/point[2],p[10].coerceIn(.59f,.88f))
        }
    }

    // 与 Sensor 相同的投影；这里的锚点已经是世界坐标，不继承盘的矩阵。
    private fun project(p:FloatArray,x:Float,y:Float,z:Float) {
        fun dot(i:Int)=(x-p[0])*p[i]+(y-p[1])*p[i+1]+(z-p[2])*p[i+2]
        point[2]=-dot(9)
        val k=p[12]/point[2].coerceAtLeast(.025f)
        point[0]=360f+k*dot(3)
        point[1]=800f-k*dot(6)
    }

    private fun dive(cut:Int,n:Float,p:FloatArray,track:FloatArray) {
        val chase=ease(n,174f,198f)
        val brake=ease(n,209f,219f)-ease(n,219f,230f)
        val tuck=ease(n,212f,230f)
        val touch=ease(n,228f,240f)
        val hook=ease(n,240f,247f)
        val slip=ease(n,249f,254f)
        val out=ease(n,250f,264f)
        val emerge=1f-ease(n,92f,109f)
        val pinch=ease(n,232f,241f)
        val steal=cut==2
        val green=cut==3

        // 云后沿用原摄影坐标。到近岸才把末端的约束换成提梁本身，不能在换轨时回看旧帧。
        var x=0f; var y=0f; var depth=0f
        if (n<240f) {
            project(p,track[13],track[14],track[15])
            depth=point[2]
            x=track[16]+72f*emerge
            y=track[17]-146f*emerge+brake*(if(steal) 128f else 80f)
            if (steal) x+=65f*(chase-tuck)-46f*brake
            if (green) x-=52f*(chase-tuck)
            if (n in 130f..192f) {
                project(p,track[13],0f,track[15])
                rows[5][2]=point[0]; rows[5][3]=point[1]
            }
        }
        if (n>228f) {
            Sensor.project(p,1,-.00661f,1.20548f,.0022f,point)
            depth+=(point[2]-depth)*touch
            x+=(point[0]-x)*touch
            y+=(point[1]-y)*touch
        }
        x+=out*(if(steal) 830f else 564f)
        y-=out*(if(steal) 437f else 770f)
        val r=(.0205f*p[12]/depth.coerceAtLeast(.025f)).coerceIn(8.4f,34f)+3f*emerge
        val angle=when (cut) {
            2 -> .65f+.21f*tuck+.18f*brake-.39f*hook+.42f*slip
            3 -> .34f-.17f*tuck+.29f*hook+.16f*slip
            else -> .46f-.17f*tuck+.10f*brake+.38f*hook-.23f*slip
        }
        val tilt=if (green) .58f*angle else .77f*angle
        val trial=if (steal) ease(n,138f,159f)-ease(n,159f,170f) else 0f
        val gap=if (green) 2.97f*r else
            r*(1.47f+.79f*trial+(if(steal) 1.53f else .89f)*(tuck-pinch)-.26f*pinch+1.42f*slip)
        if (green) {
            // 侧挑：左筷的侧边贴梁；另一端的葱不松手。
            x+=(gap*cos(tilt)+.74f*r)*touch
            y+=(gap*sin(tilt)-.61f*r)*touch
            put(4,x,y,2.14f*r,.80f-.09f*tuck+.12f*hook)
        }
        pair(x,y,depth,r,angle,if (green) -.006f else .052f-.06f*trial-.073f*slip,
            gap,if (green) .012f else .032f,tilt)
        val load=ease(n,238f,243f)-ease(n,243f,252f)
        put(3,ease(n,93f,104f),.81f*brake-.64f*load+.58f*slip,
            4f*emerge+2f*(chase-tuck)+12f*out*(1f-out),1f-ease(n,177f,222f))
        rows[5][0]=ease(n,227f,240f)-ease(n,250f,253f)
        rows[5][1]=ease(n,238f,241f)-ease(n,242f,248f)
    }

    fun at(cut:Int,n:Float,p:FloatArray,track:FloatArray) {
        for (row in rows) row.fill(0f)
        when {
            cut !in 1..3 -> return
            n in 91f..264f -> dive(cut,n,p,track)
            cut==1 && n in 390f..488f -> serve(n,p)
            cut==2 && n in 516f..541f -> steal(n)
            cut==3 && n in 378f..446f -> garnish(n,p)
        }
    }
}
