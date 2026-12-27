package com.suian.shiyungacha

import kotlin.math.asin
import kotlin.math.atan2

/**
 * 笼内这一拍借用早市的摄影机和装盘锚点。盘子离开篦面后才交给端盘动画。
 * 与背景共用时钟与 TableAct；按绝对帧求姿态，直接从揭盖重播不需要上一帧。
 */
internal class BasketLens(private val clock: BoardTiming, private val play: Rail) {
    private val table=TableAct(play)
    private val p=FloatArray(Rail.ACTING)
    private val foot=FloatArray(3)
    val reveal=clock.frame("dish")

    fun carry(ms:Float, height:Float, hand:TrayPose):TrayPose {
        if(ms>=HANDOFF)return hand
        val n=clock.source(reveal+ms*.06f)
        play.sample(n,p)
        table.pose(n,p)
        // 原片青花碟的局部半径 .472，足底 -.064。models.mat 将竹篦表面抬高了 .020。
        Sensor.project(p,2,0f,-.044f,0f,foot)
        val scale=p[12]*.5f/foot[2]
        val depth=foot[2]/.944f
        val angle=asin(p[10])*DEGREES
        val yaw=-atan2(p[9],p[11])*DEGREES
        // 先跟进，透过水汽看清褶子，再挑离底板，近侧接手。影子仍落在盘足的投影处。
        val grip=smooth(500f,HANDOFF,ms)
        val lift=hand.lift*smooth(505f,805f,ms)
        fun blend(a:Float,b:Float,t:Float=grip)=a+(b-a)*t
        return TrayPose(
            blend(foot[0]*.5f,hand.x),
            blend(foot[1]*height/1600f,hand.y+hand.lift,smooth(655f,HANDOFF,ms))-lift,
            blend(scale*.944f,hand.width),blend(angle,hand.pitch),blend(yaw,hand.yaw),
            hand.roll*grip,hand.tip*grip,blend(depth,hand.depth),lift,
            smooth(90f,465f,ms),0f,hand.lagX*grip,hand.lagZ*grip,1f-grip
        )
    }

    private companion object {
        const val DEGREES=57.29578f
        const val HANDOFF=1000f
    }
}
