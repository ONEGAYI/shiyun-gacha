package com.suian.shiyungacha

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/**
 * 晨光版共用的挑盖、推盘和镜头。所有变换都从当前快门样本重算，前后拖动不积累状态。
 * 主轴始终是世界 +Y，镜头近大远小；饭碟的位移不是全屏放大。
 */
internal class TableAct(play:Rail) {
    private val still=FloatArray(Rail.ACTING).also { play.sample(374f,it) }
    private val rad=(PI/180).toFloat()

    fun pose(n:Float,p:FloatArray) {
        if (n>240f && n<286f) pry(n,p)
        if (n<=374f) return
        offer(n,p)
        frame(n,p)
    }

    // 筷尖勾住提梁，先有一个短撬而不是凭空起飞。
    private fun pry(n:Float,p:FloatArray) {
        val pry=smooth(240f,247f,n)*smooth(256f,250f,n)
        val strain=smooth(240f,244f,n)*smooth(248f,245f,n)
        val fly=smooth(251f,262f,n)*smooth(286f,265f,n)
        val tilt=.078f*pry-.052f*fly
        val c=cos(tilt); val s=sin(tilt)
        for(i in 0..2) {
            val x=p[29+i]; val y=p[33+i]
            p[29+i]=c*x+s*y
            p[33+i]=c*y-s*x
            // 止口是支点，不让盖背穿到笼内。
            p[41+i]+=1.045f*(y-p[33+i])
        }
        p[42]+=.108f*pry-.011f*strain
        p[41]+=.076f*fly
        val roll=.6f*(strain-.6f*fly)*rad
        for(i in 0..2) {
            val x=p[3+i]; val y=p[6+i]
            p[3+i]=x*cos(roll)+y*sin(roll)
            p[6+i]=y*cos(roll)-x*sin(roll)
        }
    }

    private fun offer(n:Float,p:FloatArray) {
        val push=smooth(426f,461f,n)
        val coast=smooth(438f,455f,n)-smooth(455f,461f,n)
        val x=-.074f+.098f*push
        val z=-.24f+.53f*push+.018f*coast
        p[57]+=x; p[59]+=z
        p[73]+=x; p[75]+=z
        // 碟子刹住了，蛋还会往前轻轻蹭一下。
        val slip=.021f*(smooth(461f,464f,n)-smooth(464f,471f,n))
        p[75]+=slip
    }

    private fun mix(a:Float,b:Float,w:Float)=a+(b-a)*w
    private fun frame(n:Float,p:FloatArray) {
        val t=smooth(374f,419f,n)
        val arc=smooth(374f,418f,n)
        val serve=smooth(464f,498f,n)
        val yaw=8f*arc*rad
        val pitch=mix(10f,26f,arc)*rad
        val reach=2.40f-.18f*serve
        val lens=1780f+80f*serve
        val cx=-.014f-.01f*serve
        val cy=1.162f
        val cz=.035f+.104f*serve
        val x=sin(yaw); val z=cos(yaw)
        val h=sin(pitch); val r=cos(pitch)
        p[3]=z; p[4]=0f; p[5]=-x
        p[6]=-h*x; p[7]=r; p[8]=-h*z
        p[9]=r*x; p[10]=h; p[11]=r*z
        p[12]=mix(still[12],lens,t)
        val d=1f/mix(1f/6.65f,1f/reach,t)
        p[0]=mix(still[0]-6.65f*still[9],cx,t)+d*p[9]
        p[1]=mix(still[1]-6.65f*still[10],cy,t)+d*p[10]
        p[2]=mix(still[2]-6.65f*still[11],cz,t)+d*p[11]
    }

    fun focus(n:Float,lens:FloatArray) {
        if (n>374f) lens[1]=mix(46f,19f,smooth(374f,409f,n))
    }
}
