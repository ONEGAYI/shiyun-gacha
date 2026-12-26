package com.suian.shiyungacha

import android.view.TextureView
import android.view.View
import android.view.Window
import android.os.Build
import android.os.Debug
import android.os.PowerManager
import java.io.File

internal class Pulse(val run: Int, var base: Long, val startFrame: Int, capacity: Int=4096) {
    class Rows(capacity: Int) {
        private val rows = LongArray(capacity*5)
        @Volatile private var size=0
        var lost=0
            private set
        fun put(t:Long, f:Int, x:Long=0L, y:Long=0L, z:Int=0) {
            val i=size*5
            if(i>=rows.size){lost++;return}
            rows[i]=t
            rows[i+1]=f.toLong()
            rows[i+2]=x
            rows[i+3]=y
            rows[i+4]=z.toLong()
            size++
        }
        fun flush(out:StringBuilder,tag:String) {
            val n=size
            for (r in 0 until n) {
                out.append(tag)
                for(c in 0..4)out.append(',').append(rows[5*r+c])
                out.append('\n')
            }
        }
    }
    val warm=Rows(6)
    val driver=Rows(capacity)
    val render=Rows(capacity)
    val texture=Rows(capacity)
    val ack=Rows(capacity)
    fun csv(end:Long, shown:Int):String = buildString {
        appendLine("run,$run,$base,$end,$startFrame,$shown,${warm.lost+driver.lost+render.lost+texture.lost+ack.lost}")
        warm.flush(this,"warm")
        driver.flush(this,"tick")
        render.flush(this,"draw")
        texture.flush(this,"update")
        ack.flush(this,"uiAck")
    }
}

// 仅调试包私有请求，进入一轮前预分配，播放阶段不做日志、文件或跨进程操作。
internal class BoardProbe private constructor(
    private val window:Window, private val entered:Long, val request:ScreeningRequest,
    private val directory:File,
) {
    companion object {
        fun open(window:Window,entered:Long):BoardProbe? {
            val file=File(window.context.cacheDir,"morning-once")
            if (!file.isFile) return null
            val request=ScreeningRequest.parse(file.readText())
            if (!file.delete() || request==null) return null
            return BoardProbe(window,entered,request,window.context.cacheDir)
        }
    }
    var current:Pulse?=null
        private set
    private var runs=0
    private var witness:FrameWitness?=null
    var firstUpdate=0L
    var mark=request.witness
        private set

    fun arm(f:Int,view:View) {
        if(f!=0 || runs>=request.count) return
        current=Pulse(++runs,0,f)
        mark=request.witness
        if(mark) {
            witness=FrameWitness(window,view as TextureView,directory).also { it.start(runs) }
        }
    }
    fun cancel() {
        witness?.stop()
        witness=null
        mark=false
        current=null
        runs=request.count
    }

    fun finish(view:BoardTexture,end:Long,shown:Int,updates:Int,again:()->Unit) {
        val p=current ?: return
        val target=view.target
        // 等待末帧在窗口交换完成。延迟与导出时间均不计入放映。
        target.postDelayed({
            if (current!==p) return@postDelayed
            current=null
            witness?.stop()
            witness=null
            val first=firstUpdate
            val hz=target.display?.refreshRate ?: 0f
            val pm=target.context.getSystemService(PowerManager::class.java)
            val status=if(Build.VERSION.SDK_INT>=29)pm.currentThermalStatus else -1
            val round=p.run
            Thread({
                val mem=Debug.MemoryInfo()
                Debug.getMemoryInfo(mem)
                val file=File(directory,"morning-${round}.csv")
                val temp=File(directory,"morning-${round}.tmp")
                temp.writeText(p.csv(end,shown)+"device,$entered,$first,$hz,$updates,${mem.totalPss},$status\n")
                check(temp.renameTo(file))
            },"sample-export").start()
            if (round<request.count && status<2) {
                target.postDelayed({ if (runs==round && current==null) again() },1600)
            } else if (mark) {
                mark=false
                view.reprint()
            }
        },250)
    }
}
