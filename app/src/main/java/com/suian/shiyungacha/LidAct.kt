package com.suian.shiyungacha

import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

/** V15 独立分镜。先采样 HeroShot，再按绝对帧摆放笼盖，快门两端可独立求值。 */
internal object LidAct {
    fun visible(n:Float)=n in 87f..374f || n in 494f..542f

    fun pose(n:Float,p:FloatArray,aspect:Float,cut:Int=0) {
        when {
            // 保留撞镜的两格停顿和机身回震。贴玻璃后的盖心距镜头 2.674。
            n>304f && n<374f -> slip(n,p,cut)
            cut>0 && n in 494f..542f -> answer(n,p,cut)
            n in 494f..542f -> peek(n,p,aspect)
        }
    }

    private fun slip(n:Float,p:FloatArray,cut:Int) {
        // 第一次用力斜拽，第二次换边、只够扣回半截。用压篾的转向读出着力点。
        val left=smooth(304f,317f,n)
        val pull=smooth(317f,323f,n)
        val right=smooth(328f,338f,n)
        val hook=smooth(338f,342f,n)
        val t=((n-348f)/26f).coerceAtLeast(0f)
        val fall=t*t
        // 以 1600 高传感器标记重心；两端对齐原轨的黏住姿势和出画姿势。
        val x=25.90f-110f*left+64f*pull+122f*right-44f*hook+25.57f*fall
        val y=-47.49f+238f*left-121f*pull+269f*right-64f*hook+1457.94f*fall
        val roll=10.8f-15f*left+11f*pull+16f*right-8f*hook-28.9f*fall
        val wobble=smooth(306f,317f,n)-smooth(317f,325f,n)-smooth(329f,338f,n)+smooth(338f,346f,n)
        val tug=when(cut){1->-17f;2->34f;3->-38f;else->0f}*wobble
        place(p,x+tug,y,2.674f,1f,roll+tug*.17f,0f)
    }

    // 送餐时从左侧探身确认。偷嘴时先给筷子打掩护，再向左弹起；
    // 最后一道只探身、歪头，等看清那一撮肉末才撤退。
    private fun answer(n:Float,p:FloatArray,cut:Int) {
        val rise=smooth(494f,510f,n)
        val lean=smooth(516f,524f,n)
        val startle=smooth(528f,531f,n)
        val hit=smooth(528f,530f,n)*smooth(534f,531f,n)
        val fall=smooth(532f,542f,n)
        val guard=if(cut==2) hit else 0f
        val side=if(cut==1) -1 else 1
        val x=side*(286f-79f*rise-48f*lean+94f*fall)-59f*guard
        val y=1250f-213f*rise-107f*lean+23f*startle+366f*fall-142f*guard
        val roll=side*(4f+7f*rise+(if(cut==3) 17f else 6f)*lean-12f*startle+24f*guard)
        val depth=.88f
        place(p,x,y,depth,350f*depth/p[12],roll,10f+6f*lean-8f*guard)
    }

    private fun peek(n:Float,p:FloatArray,aspect:Float) {
        // 只冒出盖沿，停一拍，才敢歪过来。被看见后先缩头再加速撤回。
        val edge=smooth(494f,510f,n)
        val lean=smooth(516f,524f,n)
        val flinch=smooth(530f,533f,n)
        val t=((n-532f)/10f).coerceAtLeast(0f)
        val hide=t*t
        val x=aspect*800f*(.82f-.16f*edge-.14f*lean+.04f*flinch+.30f*hide)
        val y=1220f-188f*edge-152f*lean+32f*flinch+394f*hide
        val roll=4f+4f*edge+10f*lean-5f*flinch-16f*hide
        // 近景道具按相同视尺寸摆放，留下外圈、两道压篾和右侧出画的余量。
        val depth=.88f
        place(p,x,y,depth,365f*depth/p[12],roll,11f+8f*lean)
    }

    /** 盖底朝镜头，先绕视线转，再绕屏幕水平轴抬头。局部 +Y 指向背面的提梁。 */
    private fun place(p:FloatArray,x:Float,y:Float,depth:Float,size:Float,roll:Float,tilt:Float) {
        val a=roll*(PI/180).toFloat()
        val b=tilt*(PI/180).toFloat()
        val c=cos(a); val s=sin(a)
        val h=sin(b); val r=cos(b)
        for(i in 0..2) {
            val right=p[3+i]; val up=p[6+i]; val back=p[9+i]
            val vertical=r*up-h*back
            p[29+i]=size*(c*right+s*vertical)
            p[33+i]=-size*(h*up+r*back)
            p[37+i]=size*(-s*right+c*vertical)
            p[41+i]=p[i]+depth*((x*right-y*up)/p[12]-back)-1.045f*p[33+i]
        }
    }

    fun focus(n:Float,p:FloatArray,lens:FloatArray) {
        if(n in 348f..364f) {
            // 第二抓松脱后才开始拉焦，让失重的前几格仍能看清竹编。
            val pull=smooth(352f,364f,n)
            val depth=(p[0]-p[41])*p[9]+(p[1]-p[42])*p[10]+(p[2]-p[43])*p[11]
            val weave=depth+.931f
            lens[0]=weave+(6.72f-weave)*pull
            lens[1]=34f+12f*pull
        } else if(n in 490f..553f) {
            // 偷看时渐收光圈，焦点只往前让半步，保住蛋面和近处压篾的纹路。
            val peek=smooth(490f,510f,n)*smooth(553f,533f,n)
            lens[0]+=(1.41f-lens[0])*peek
            lens[1]+=(8f-lens[1])*peek
        }
    }
}
