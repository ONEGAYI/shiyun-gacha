package com.suian.shiyungacha

import android.content.Context
import android.graphics.Bitmap
import android.graphics.SurfaceTexture
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.util.Log
import android.view.Surface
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

    fun expose(view:TextureView, plate:PrizePlate, n:Float) {
        check(view.getBitmap(raster) === raster)
        if (n>=423f) {
            ink.draw(Density(1f),LayoutDirection.Ltr,Canvas(raster.asImageBitmap()),
                Size(WIDTH.toFloat(),HEIGHT.toFloat())) { plate.press(this,n) }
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
    context:Context, private val timing:BoardTiming, private val plate:PrizePlate,
    private val proof:ProofFrames?, private val appeared:(Int)->Unit,
    private val complete:()->Unit, private val fail:()->Unit,
) : TextureView(context), TextureView.SurfaceTextureListener {
    private val thread=HandlerThread("Shiyun-board").apply { start() }
    private val queue=Handler(thread.looper)
    private val ui=Handler(Looper.getMainLooper())
    private val home=MarketFrame(Meal.entries,0f,Quality.FINE)
    private val budget=Budget(WIDTH,HEIGHT,BoardTiming.FPS,1f)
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

    init { surfaceTextureListener=this }

    private fun alive(g:Int) = !closed && generation==g

    private fun renderTask(g:Int, job:()->Unit) {
        if (!alive(g)) return
        try { job() } catch (e:Exception) {
            Log.e("ShiyunBoard","render error",e)
            ui.post { if(alive(g)) { ready=false; fail() } }
        }
    }

    override fun onSurfaceTextureAvailable(t:SurfaceTexture,w:Int,h:Int) {
        val g=++generation
        t.setDefaultBufferSize(WIDTH,HEIGHT)
        queue.post {
            renderTask(g) {
                val engine=stage ?: Stage.create(context.assets,board=true,cut=timing.choice.id).also { stage=it }
                val output=Surface(t).also { surface=it }
                chain=engine.attach(output,budget)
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
        t.setDefaultBufferSize(WIDTH,HEIGHT)
    }

    fun seek(frame:Int) {
        requested=frame.coerceIn(0,timing.last)
        pump()
    }

    private fun pump() {
        if (!ready || closed || pending!=null || requested==shown) return
        val g=generation
        val f=requested
        pending=f
        fun submit() {
            renderTask(g) {
                val n=timing.source(f.toFloat())
                val sent=checkNotNull(stage).render(checkNotNull(chain),System.nanoTime(),n,
                    f.toFloat()/BoardTiming.FPS,budget.detail,true,home,null)
                if (!sent) {
                    queue.postDelayed({ submit() },3L)
                } else if (proof==null) {
                    // 放映走提交时钟。TextureView 可以合并通知，不能让一次未回调堵住后面的拖动。
                    ui.post {
                        if (alive(g)) {
                            pending=null
                            shown=f
                            postInvalidateOnAnimation()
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
        updates++
        if (proof==null) return
        val f=pending ?: return
        val g=generation
        pending=null
        shown=f
        ui.post {
            renderTask(g) {
                proof.expose(this,plate,timing.source(f.toFloat()))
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

    override fun onSurfaceTextureDestroyed(t:SurfaceTexture):Boolean {
        generation++
        pending=null
        shown=-1
        ready=false
        return !queue.post { detach(); t.release() }
    }

    fun release() {
        if (closed) return
        closed=true
        queue.post {
            detach()
            stage?.close()
            stage=null
            thread.quitSafely()
        }
    }
}
