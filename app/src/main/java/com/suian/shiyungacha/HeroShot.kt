package com.suian.shiyungacha

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** 在原轨采样上调整表演。输入是绝对帧，快门两端和直接跳到定格都不依赖上一帧。 */
internal class HeroShot(private val play:Rail) {
    private val hit=FloatArray(Rail.ACTING).also { play.sample(288f,it) }
    private val still=FloatArray(Rail.ACTING).also { play.sample(374f,it) }

    fun pose(n:Float,p:FloatArray,egg:Boolean,aspect:Float) {
        if (n in 288f..299f) recoil(n,p)
        if (n<=374f) return
        if (n in 402f..411f) land(n,p,egg)
        dolly(n,p,egg,aspect)
    }

    private fun mix(a:Float,b:Float,t:Float)=a+(b-a)*t

    private fun recoil(n:Float,p:FloatArray) {
        // 贴住两帧，再沿撞击的反方向卸力。盖子回到原来的黏附位置，两次回抓仍走原轨。
        if (n<=290f) {
            hit.copyInto(p)
            return
        }
        play.sample(299f,p)
        val release=smooth(290f,296f,n)
        for (i in 29..44) p[i]=mix(hit[i],p[i],release)
        val kick=1f-1.24f*smooth(290f,293f,n)+.3f*smooth(293f,296f,n)-.06f*smooth(296f,299f,n)
        for (i in 0..2) p[i]=mix(still[i],hit[i],kick)
        val roll=(-1.5*PI/180).toFloat()*kick
        val c=cos(roll); val s=sin(roll)
        for (i in 0..2) {
            p[3+i]=c*still[3+i]+s*still[6+i]
            p[6+i]=c*still[6+i]-s*still[3+i]
        }
    }

    private fun land(n:Float,p:FloatArray,egg:Boolean) {
        val lift=if(egg) 404f else 405f
        val t=((n-lift)/(411f-lift)).coerceAtLeast(0f)
        play.sample(402f+9f*t,p)
        // 原片的二跳约 .112 高。签停得更久，只留下很轻的一跳。
        val arc=4f*t*(1f-t)
        if (!egg) {
            p[90]-=.088f*arc
            return
        }
        p[74]-=.058f*arc
        val height=1f-.12f*smooth(402f,404f,n)+.165f*smooth(404f,407f,n)-.045f*smooth(407f,411f,n)
        val width=1f/sqrt(height)
        // 按世界轴缩放，绕当前支撑面收缩，两个横轴补回体积。
        for (i in 61..69 step 4) {
            p[i]*=width
            p[i+1]*=height
            p[i+2]*=width
        }
        // 碟心 .894；蛋侧胀到第一段斜坡时，支撑高度已升到 .896。
        val support=.896f+.054f*arc
        p[74]=mix(support,p[74],height)
    }

    private fun dolly(n:Float,p:FloatArray,egg:Boolean,aspect:Float) {
        // 从滑盖原机位绕到盘前；用逆距离安排屏幕增速，落盘后留一点余推。
        val push=.974f*smooth(374f,430f,n)+.026f*smooth(421f,471f,n)
        val arc=smooth(374f,443f,n)
        val yaw=(12*PI/180).toFloat()*arc
        val pitch=((10f+3f*arc)*PI/180).toFloat()
        val x=sin(yaw); val z=cos(yaw)
        val h=sin(pitch); val r=cos(pitch)
        p[3]=z; p[4]=0f; p[5]=-x
        p[6]=-h*x; p[7]=r; p[8]=-h*z
        p[9]=r*x; p[10]=h; p[11]=r*z
        val wide=if(egg) ((aspect-.45f)/.1125f).coerceIn(0f,1f) else 0f
        p[12]=mix(still[12],2050f+280f*wide,push)
        val d=1f/mix(1f/6.65f,1f/2.1f,push)
        // 签的右侧有流苏，取轮廓中心而非模型原点。
        p[0]=mix(still[0]-6.65f*still[9],if(egg) .007f else .042f,push)+d*p[9]
        p[1]=mix(still[1]-6.65f*still[10],if(egg) 1.155f else 1.215f,push)+d*p[10]
        p[2]=mix(still[2]-6.65f*still[11],-.007f,push)+d*p[11]
    }

    fun focus(n:Float,p:FloatArray,egg:Boolean,lens:FloatArray) {
        if (n in 288f..299f) {
            lens[0]=mix(2.667f,2.56f,smooth(290f,299f,n))
        } else if (n>=348f) {
            val pull=smooth(348f,364f,n)
            val food=smooth(374f,386f,n)
            val o=if(egg) 73 else 89
            val depth=(p[0]-p[o])*p[9]+(p[1]-p[o+1])*p[10]+(p[2]-p[o+2])*p[11]
            // 焦点从近处的编篾移向后方，再跟住食物朝镜头的表面。
            lens[0]=mix(mix(2.56f,6.72f,pull),depth-(if(egg) .14f else .035f),food)
            lens[1]=mix(mix(34f,46f,pull),34f,food)
        }
    }
}
