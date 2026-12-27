package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.SurfaceTexture
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Log
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import android.view.View
import java.util.concurrent.CountDownLatch
import android.view.TextureView
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import com.google.android.filament.SwapChain
import java.io.File
import java.util.Locale

internal const val WIDTH = 720
internal const val HEIGHT = 1600

/** 只读调试包私有缓存里的取帧请求。既不录制其他窗口，也不接受外部 Intent 路径。 */
internal class ProofFrames private constructor(private val folder: File, val frames: List<Int>) {
    companion object {
        fun take(context:Context, timing:BoardTiming):ProofFrames? {
            val request=File(context.cacheDir,"board.frames")
            if (!request.isFile) return null
            val frames=timing.selection(request.readText().trim())
            check(request.delete())
            val folder=File(context.cacheDir,"proof")
            check(folder.isDirectory || folder.mkdirs())
            File(folder,"finished").delete()
            return ProofFrames(folder,frames)
        }
    }

    private val raster=Bitmap.createBitmap(WIDTH,HEIGHT,Bitmap.Config.ARGB_8888)
    private val ink=CanvasDrawScope()
    private var index=0
    val target get() = frames[index]

    fun expose(view:TextureView, plate:PrizePlate, timing:BoardTiming) {
        check(view.getBitmap(raster) === raster)
        val n=timing.source(target.toFloat())
        if (n>=420f) {
            ink.draw(Density(1f),LayoutDirection.Ltr,Canvas(raster.asImageBitmap()),
                Size(WIDTH.toFloat(),HEIGHT.toFloat())) { plate.press(this,n,timing.sealFrame(target)) }
        }
    }

    // 一次只持有一张位图。上张关好文件才允许提交下一张，不按系统帧率推断帧号。
    fun save():Boolean {
        val name=String.format(Locale.ROOT,"%04d.png",target)
        File(folder,name).outputStream().buffered().use {
            check(raster.compress(Bitmap.CompressFormat.PNG,100,it))
        }
        index++
        if (index==frames.size) {
            File(folder,"finished").writeText(frames.joinToString(","))
            Log.i("ShiyunBoard","proof complete: $index")
            return true
        }
        if (index%30==0) Log.i("ShiyunBoard","proof $index/${frames.size}")
        return false
    }
}

/** 实时放映可以跳过落后的帧；取景时必须等纹理交换成功，不能拿上一张补帧。 */
internal class BoardTexture(
    private val context:Context, private val timing:BoardTiming, private val dish:DishReveal?, private val plate:PrizePlate,
    private val proof:ProofFrames?, private val meter:BoardProbe?, private val mode:PathMode,
    private val appeared:(Int)->Unit,
    private val complete:()->Unit, private val family:FamilyFilm? = null, private val fail:()->Unit,
) : TextureView.SurfaceTextureListener, SurfaceHolder.Callback {
    private val thread=HandlerThread("Shiyun-board").apply { start() }
    private val queue=Handler(thread.looper)
    private val ui=Handler(Looper.getMainLooper())
    private val home=MarketFrame(Meal.entries,0f,family?.quality ?: Quality.FINE)
    private val budget=family?.budget ?: Budget(WIDTH,HEIGHT,BoardTiming.FPS,1f)
    private var run:FamilyFilm.Run?=null
    private var recorded:FamilyFilm.Run?=null

    fun startRecording() {
        val source=family ?: return
        stopRecording("cancel")
        val next=source.Run()
        run=next
        queue.post { recorded=next }
    }

    fun stopRecording(reason:String) {
        val current=run ?: return
        run=null
        queue.post {
            recorded=null
            current.finish(reason)
        }
    }
    private var stage:Stage?=null
    private var surface:Surface?=null
    private var chain:SwapChain?=null
    @Volatile private var generation=0
    @Volatile private var closed=false
    private var pending:Int?=null
    private var shown=-1
    private var requested=proof?.target ?: 0
    private var ready=false
    var updates=0
        private set

    val target: View = if (mode.useSurface(timing.scene,proof!=null)) {
        // 片面保持原尺寸，不让每帧都经过窗口纹理的再次采样与提交。
        SurfaceView(context).apply {
            holder.setFixedSize(budget.w,budget.h)
            holder.addCallback(this@BoardTexture)
        }
    } else TextureView(context).apply { surfaceTextureListener=this@BoardTexture }

    private fun alive(g:Int) = !closed && generation==g

    private fun renderTask(g:Int, job:()->Unit) {
        if (!alive(g)) return
        try { job() } catch (e:Exception) {
            Log.e("ShiyunBoard","render error",e)
            ui.post { if(alive(g)) { ready=false; fail() } }
        }
    }

    override fun onSurfaceTextureAvailable(t:SurfaceTexture,w:Int,h:Int) {
        t.setDefaultBufferSize(budget.w,budget.h)
        attach { Surface(t).also { surface=it } }
    }

    override fun surfaceCreated(holder:SurfaceHolder) {
        val borrowed=holder.surface
        // 仅向此图层声明片源节拍，让系统有机会在布景期间就选好刷新率。
        // 不改变设备设置，不要求非无缝切换。系统仍可忽略请求，选格仍以实测时钟为准。
        if (Build.VERSION.SDK_INT>=31) {
            mode.surfaceFps(timing.scene,proof!=null,Build.VERSION.SDK_INT)?.let { fps ->
                borrowed.setFrameRate(fps.toFloat(),Surface.FRAME_RATE_COMPATIBILITY_FIXED_SOURCE,
                    Surface.CHANGE_FRAME_RATE_ONLY_IF_SEAMLESS)
            }
        }
        attach { borrowed } // 由 holder 所有，销毁时只卸载交换链。
    }

    override fun surfaceChanged(holder:SurfaceHolder,format:Int,width:Int,height:Int) = Unit

    private fun attach(output:()->Surface) {
        val g=++generation
        queue.post {
            renderTask(g) {
                val engine=stage ?: Stage.create(context.assets,timing.scene.show,dish).also { stage=it }
                chain=engine.attach(output(),budget)
                fun prepare() {
                    renderTask(g) {
                        if (!engine.warmNext()) {
                            queue.postDelayed({ prepare() },4L)
                        } else {
                            engine.prepareFilm()
                            ui.post { if(alive(g)) { ready=true; pump() } }
                        }
                    }
                }
                prepare()
            }
        }
    }

    override fun onSurfaceTextureSizeChanged(t:SurfaceTexture,w:Int,h:Int) {
        t.setDefaultBufferSize(budget.w,budget.h)
    }

    fun seek(frame:Int) {
        requested=(family?.frame(frame) ?: frame).coerceIn(0,timing.last)
        pump()
    }

    fun reprint() {
        shown=-1
        pump()
    }

    private fun pump() {
        if (!ready || closed || pending!=null || requested==shown) return
        val g=generation
        val f=requested
        pending=f
        val pulse=meter?.current
        val mark=meter?.mark==true
        val requestNs=if(pulse!=null) System.nanoTime() else 0L
        fun submit() {
            renderTask(g) {
                val call=if(pulse!=null || recorded!=null) System.nanoTime() else 0L
                val n=timing.source(f.toFloat())
                val engine=checkNotNull(stage)
                if(meter?.request?.witness==true) engine.witnessFrame(if(mark) f else -1)
                val sent=engine.render(checkNotNull(chain),System.nanoTime(),n,
                    f.toFloat()/BoardTiming.FPS,budget.detail,true,home,null)
                val returned=if(pulse!=null || recorded!=null) System.nanoTime() else 0L
                recorded?.meter?.frame(call,sent,returned-call)
                pulse?.render?.put(returned,f,requestNs,call,if(sent) 1 else 0)
                if (!sent) {
                    queue.postDelayed({ submit() },3L)
                } else if (proof==null) {
                    // 放映走提交时钟。TextureView 可以合并通知，不能让一次未回调堵住后面的拖动。
                    ui.post {
                        if (alive(g)) {
                            pulse?.ack?.put(System.nanoTime(),f,returned)
                            pending=null
                            shown=f
                            if (target is TextureView) target.postInvalidateOnAnimation()
                            appeared(f)
                            pump()
                        }
                    }
                }
            }
        }
        queue.post { submit() }
    }

    override fun onSurfaceTextureUpdated(t:SurfaceTexture) {
        meter?.let { obs ->
            val now=System.nanoTime()
            if(obs.firstUpdate==0L) obs.firstUpdate=now
            obs.current?.texture?.put(now,updates+1)
        }
        run?.updated()
        updates++
        if (proof==null) return
        val f=pending ?: return
        val g=generation
        pending=null
        shown=f
        ui.post {
            renderTask(g) {
                proof.expose(target as TextureView,plate,timing)
                queue.post {
                    renderTask(g) {
                        val end=proof.save()
                        ui.post {
                            if (alive(g)) {
                                if (end) complete() else seek(proof.target)
                            }
                        }
                    }
                }
            }
        }
    }

    private fun detach() {
        chain?.let { stage?.detach(it) }
        chain=null
        surface?.release()
        surface=null
    }

    private fun disconnect() {
        generation++
        pending=null
        shown=-1
        ready=false
    }

    override fun onSurfaceTextureDestroyed(t:SurfaceTexture):Boolean {
        disconnect()
        return !queue.post { detach(); t.release() }
    }

    override fun surfaceDestroyed(holder:SurfaceHolder) {
        disconnect()
        // 回调返回前必须停止用借用的 Surface；渲染线程从不反向等待 UI。
        val fence=CountDownLatch(1)
        if (queue.post { try { detach() } finally { fence.countDown() } }) fence.await()
    }

    fun release() {
        if (closed) return
        stopRecording("cancel")
        closed=true
        queue.post {
            detach()
            stage?.close()
            stage=null
            thread.quitSafely()
        }
    }
}
