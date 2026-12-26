package com.suian.shiyungacha

import android.content.Context
import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.os.PowerManager
import android.os.SystemClock
import android.os.Trace
import android.util.Log
import android.view.Choreographer
import android.view.Surface
import android.view.SurfaceHolder
import android.view.SurfaceView
import java.util.concurrent.CountDownLatch
import android.view.TextureView
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.android.filament.SwapChain
import java.util.concurrent.atomic.AtomicReference

private const val TAG = "ShiyunStage"

// 只在外部明确开启应用跟踪时发数值，不采集奖池名、菜名或触摸坐标。
internal fun traceRail(counter: String, value: Long) {
    if (Build.VERSION.SDK_INT >= 29 && Trace.isEnabled()) Trace.setCounter(counter,value)
}

/** 单实例引擎。只有这条线程能进入 Filament、连接窗口、推进剧情或操作播放器。 */
internal class Theatre(val app: Context) {
    private val thread = HandlerThread("Shiyun-render").apply { start() }
    val queue = Handler(thread.looper)
    private var prepared: Result<Stage>? = null
    private var last60P95Ms: Float? = null
    private var cue: MediaPlayer? = null

    private fun localSound() = runCatching { MediaPlayer.create(app, R.raw.plunge) }
        .onFailure { Log.w(TAG,"无法载入本地声轨",it) }.getOrNull()

    fun primeSound() {
        if (cue==null) cue=localSound()
    }

    fun takeSound(): MediaPlayer? = cue?.also { cue=null } ?: localSound()

    fun dropSound() {
        cue?.release()
        cue=null
    }

    init {
        // 让图集解码和 Compose 第一次布局并行；所有后继取用都位于同一消息队列。
        queue.post { prepared = runCatching { Stage.create(app.assets) } }
    }

    fun prepare(): Stage = checkNotNull(prepared).getOrThrow()

    fun quality(requested: Quality): Quality {
        if (requested != Quality.AUTO) return requested
        val hot = Build.VERSION.SDK_INT >= 29 && runCatching {
            (app.getSystemService(PowerManager::class.java)?.currentThermalStatus ?: 0) >=
                PowerManager.THERMAL_STATUS_SEVERE
        }.getOrDefault(false)
        return pickAuto(last60P95Ms, hot)
    }

    fun observe(nanos: Long?) { last60P95Ms = nanos?.div(1_000_000f) }

    fun close() {
        queue.post { dropSound(); prepared?.getOrNull()?.close(); prepared = null }
        thread.quitSafely()
    }
}

/** 一轮独占自己的时钟和计数器。旧的 UI 回调不能把后一次再抽结算掉。 */
private class Ticket(val draw: Draw, val previousEgg: Boolean?) {
    val entered = SystemClock.elapsedRealtimeNanos()
    val updates = TextureUpdates()
    val end = AtomicReference<String?>(null)
    @Volatile var firstUpdateMs: Long? = null
    @Volatile var image = -1f
}

private class Screening(private val owner: Theatre, val ticket: Ticket, quality: Quality, val budget: Budget) {
    private val head = Playhead()
    private val cadence = FrameStepper(budget.fps)
    private val meter = RunMeter(owner.app,ticket.draw.id,quality,budget.w,budget.h,budget.fps)
    private val sound = owner.takeSound()

    init {
        meter.attachUpdates(ticket.updates)
        meter.start()
    }

    fun draw(stage: Stage, chain: SwapChain, tick: Long, street: MarketFrame): String? {
        val ending = head.ending(tick)
        if (ending != null) return if (ending == "complete" && ticket.firstUpdateMs == null) "error" else ending
        if (!cadence.shouldSubmit(tick)) return null
        val frame = head.frame(tick)
        val before = System.nanoTime()
        val sent = stage.render(chain,tick,frame,head.elapsed(tick)/1e9f,budget.detail,
            ticket.draw.dish=="茶叶蛋",street,ticket.previousEgg)
        meter.frame(tick,sent,System.nanoTime()-before)
        if (sent) {
            ticket.image=frame
            if (!head.started && ticket.end.get()==null)
                runCatching { sound?.start() }.onFailure { Log.w(TAG,"音轨未启动",it) }
        }
        head.submitted(tick,sent,if(sent && !head.started) System.nanoTime() else tick)
        return null
    }

    fun close() {
        sound?.release()
        val reason=ticket.end.get() ?: "cancel"
        meter.finish(reason,ticket.firstUpdateMs)
        if(reason=="complete" && budget.fps==60) owner.observe(meter.intervalP95Ns)
    }
}

private data class Request(val street: MarketFrame, val draw: Draw?, val ticket: Ticket?)

/** 首页绕开 UI 的二次纹理合成。持有一个常驻独立图层，每次翻页都不创建/销毁窗口。 */
private class StreetSurface(context: Context, director: Director) : SurfaceView(context) {
    var quality: Quality = Quality.AUTO
        set(value) {
            if (field!=value) {
                field=value
                fixResolution()
            }
        }

    init { holder.addCallback(director) }

    override fun onSizeChanged(w: Int, h: Int, oldW: Int, oldH: Int) {
        super.onSizeChanged(w,h,oldW,oldH)
        fixResolution()
    }

    private fun fixResolution() {
        if (width<1 || height<1) return
        val mode=if(quality==Quality.AUTO) Quality.BALANCED else quality
        val size=dimensions(width,height,mode)
        holder.setFixedSize(size.w,size.h)
    }
}

/** 首页走 SurfaceView，演出走可逐轮计量的 TextureView。共用引擎，手势只发布最新位置。 */
private class Director(
    private val theatre: Theatre,
    private val expose: (Long)->Unit,
    private val updateTitle: (Long,Float)->Unit,
    private val firstMarketFrame: ()->Unit,
    private val unavailable: ()->Unit
) : SurfaceHolder.Callback, TextureView.SurfaceTextureListener, Choreographer.FrameCallback {
    private val ui = Handler(Looper.getMainLooper())
    private val queue = theatre.queue
    @Volatile private var request: Request? = null
    @Volatile private var watching: Ticket? = null
    @Volatile private var disposed = false
    @Volatile private var broken = false
    private var marketSurface: Surface? = null
    private var marketChain: SwapChain? = null
    private var streetWidth=0
    private var streetHeight=0
    private var detail=.5f
    private var texture: SurfaceTexture? = null
    private var width=0
    private var height=0
    private var window: Surface? = null
    private var chain: SwapChain? = null
    private var active: Screening? = null
    private var lastMode: Quality? = null
    private var resolved = Quality.BALANCED
    private var budget: Budget? = null
    private var engine: Stage? = null
    private var resumed = false
    private var scheduled = false
    private var lastDraw = 0L
    private var lastMove = 0L
    private var lastRequest: Request? = null
    private var warmed = false
    private var streetStarted = false

    fun offer(street: MarketFrame,draw: Draw?,playing: Boolean) {
        val old = request
        val ticket = if (draw!=null && playing)
            old?.ticket?.takeIf { it.draw.id==draw.id } ?: Ticket(draw,FirstLight.reprise(old?.draw,draw))
        else null
        val next = Request(street,draw,ticket)
        if (old == next) return
        request=next
        if (draw==null) traceRail("Shiyun.Request",(street.position*10000).toLong())
        if (broken) {
            if (ticket!=null) end(ticket,"error")
        } else if (old==null || old.draw != draw || ticket !== old.ticket || street.quality!=old.street.quality) {
            queue.post { schedule() }
        }
    }

    fun stop(reason: String) {
        request?.ticket?.let { end(it,reason) }
    }

    private fun end(ticket: Ticket, reason: String) {
        if (!ticket.end.compareAndSet(null,reason)) return
        if (reason!="cancel") ui.post {
            if (!disposed && request?.ticket===ticket) expose(ticket.draw.id)
        }
        queue.post { if (active?.ticket===ticket) finish(); schedule() }
    }

    private fun finish() {
        watching = null
        active?.close()
        active = null
        lastMode = null
        lastDraw = 0L
    }

    fun resume(value: Boolean) {
        if (!value) stop("pause")
        queue.post {
            resumed=value
            if (value) schedule() else {
                unschedule()
                theatre.dropSound()
            }
        }
    }

    fun dispose() {
        disposed = true
        stop("cancel")
        queue.post { unschedule(); finish(); detach(); detachStreet() }
    }

    private fun schedule() {
        if (scheduled || !resumed || disposed || broken) return
        if (request?.draw==null && marketSurface==null || request?.draw!=null && texture==null) return
        scheduled=true
        Choreographer.getInstance().postFrameCallback(this)
    }

    private fun unschedule() {
        if(scheduled) Choreographer.getInstance().removeFrameCallback(this)
        scheduled=false
    }

    override fun surfaceCreated(holder: SurfaceHolder) = Unit

    override fun surfaceChanged(holder: SurfaceHolder, format:Int, w:Int, h:Int) {
        if (w<1 || h<1 || disposed) return
        val surface=holder.surface
        queue.post {
            if (marketSurface!==surface || streetWidth!=w || streetHeight!=h) {
                detachStreet()
                marketSurface=surface
                streetWidth=w
                streetHeight=h
            }
            schedule()
        }
    }

    private fun detachStreet() {
        marketChain?.let { engine?.detach(it) }
        marketChain=null
        marketSurface=null
    }

    override fun surfaceDestroyed(holder: SurfaceHolder) {
        // 与 TextureView 不同，SurfaceHolder 的窗口仅能使用到本次回调返回为止。
        val complete=CountDownLatch(1)
        if (queue.post {
            try { detachStreet() } finally { complete.countDown() }
        }) complete.await()
    }

    override fun onSurfaceTextureAvailable(t: SurfaceTexture, w:Int,h:Int) {
        queue.post {
            texture=t; width=w; height=h
            lastMode=null; lastDraw=0
            schedule()
        }
    }

    override fun onSurfaceTextureSizeChanged(t: SurfaceTexture, w:Int,h:Int) {
        queue.post {
            if (texture===t && (width!=w || height!=h)) {
                active?.let { end(it.ticket,"pause") }
                width=w; height=h
                detach()
                schedule()
            }
        }
    }

    override fun onSurfaceTextureUpdated(t: SurfaceTexture) {
        val ticket=watching ?: return
        if(ticket.end.get()!=null) return
        val now=SystemClock.elapsedRealtimeNanos()
        ticket.updates.record(now)
        if(ticket.firstUpdateMs==null) ticket.firstUpdateMs=(now-ticket.entered)/1_000_000L
        if(ticket.image>=420f) updateTitle(ticket.draw.id,ticket.image)
    }

    override fun onSurfaceTextureDestroyed(t: SurfaceTexture):Boolean {
        stop("pause")
        // 保证在 Filament 断开交换链之前 SurfaceTexture 仍然存活。
        return !queue.post {
            if (texture===t) {
                texture=null
                finish()
                detach()
                schedule()
            }
            t.release()
        }
    }

    private fun detach() {
        chain?.let { engine?.detach(it) }
        window?.release()
        window=null
        chain=null
        budget=null
        lastMode=null
    }

    private fun resolve(stage:Stage, quality:Quality) {
        if (lastMode==quality && chain!=null) return
        val selected=theatre.quality(quality)
        val next=dimensions(width,height,selected)
        if (next!=budget || chain==null) {
            detach()
            val t=checkNotNull(texture)
            t.setDefaultBufferSize(next.w,next.h)
            val surface=Surface(t)
            window=surface
            chain=stage.attach(surface,next)
            budget=next
        }
        lastMode=quality
        resolved=selected
    }

    override fun doFrame(frameTimeNanos: Long) {
        scheduled=false
        if (disposed || broken || !resumed) return
        val req=request ?: return
        val tick=frameTimeNanos
        try {
            if (active!=null && (active?.ticket!==req.ticket || req.ticket?.end?.get()!=null)) finish()
            val draw=req.draw
            if (draw!=null && draw.meal!=Meal.BREAKFAST) return
            val stage=engine ?: theatre.prepare().also { engine=it }
            val ticket=req.ticket
            val changed=req!==lastRequest
            if (changed) lastMove=tick
            val period=when {
                ticket!=null -> 0L
                draw!=null -> 83_333_333L
                tick-lastMove<460_000_000L -> 16_666_666L
                else -> 50_000_000L
            }
            if (changed || tick-lastDraw+750_000L >= period) {
                if(draw==null) {
                    val holder=marketSurface ?: return
                    if (!holder.isValid) return
                    val target=marketChain ?: stage.attachStreet(holder,streetWidth,streetHeight)
                        .also { marketChain=it }
                    if(lastRequest?.street?.quality!=req.street.quality) {
                        detail=when(req.street.quality) {
                            Quality.SAVER -> 0f
                            Quality.FINE -> 1f
                            else -> .5f
                        }
                    }
                    if (stage.lobby(target,tick,req.street,detail)) {
                        if (!streetStarted) {
                            // 首次链接移动着色器在驱动线程上发生，提交成功不表示已经有像素。
                            stage.awaitFirstPicture()
                            streetStarted=true
                            ui.post { if (!disposed) firstMarketFrame() }
                        }
                        lastDraw=tick
                        if (!warmed && tick-lastMove>340_000_000L) {
                            warmed=stage.warmNext()
                            if (warmed) theatre.primeSound()
                        }
                    }
                } else {
                    if (texture==null) return
                    if (ticket!=null && active==null) lastMode=null
                    resolve(stage,draw.quality)
                    val chain=checkNotNull(chain)
                    val budget=checkNotNull(budget)
                    if (!warmed) {
                        stage.prepareFilm()
                        warmed=true
                        // 从下一次真实垂直同步起算，不把首次加载时间算进流星下落。
                        schedule()
                        return
                    }
                    if (ticket!=null && ticket.end.get()==null) {
                        val run=active ?: Screening(theatre,ticket,resolved,budget).also { active=it }
                        val reason=run.draw(stage,chain,tick,req.street)
                        if (run.ticket.image>=0f) watching=run.ticket
                        if (reason!=null) end(ticket,reason)
                    } else {
                        if(stage.result(chain,tick,budget.detail,draw)) lastDraw=tick
                    }
                }
                lastRequest=req
            }
            schedule()
        } catch(e:Throwable) {
            Log.e(TAG,"实时演出异常",e)
            broken=true
            req.ticket?.let { end(it,"error") }
            finish()
            ui.post {
                if (!disposed) {
                    unavailable()
                    Toast.makeText(theatre.app,"本机无法绘制演出，可继续选餐",Toast.LENGTH_LONG).show()
                }
            }
        }
    }
}

@Composable
internal fun KitchenStage(theatre: Theatre, street:MarketFrame, draw: Draw?, playing:Boolean, reveal:(Long)->Unit) {
    val latest by rememberUpdatedState(reveal)
    var nameId by remember { mutableLongStateOf(-1L) }
    var titleFrame by remember { mutableFloatStateOf(0f) }
    var failed by remember { mutableStateOf(false) }
    var streetReady by remember(theatre) { mutableStateOf(false) }
    val director = remember(theatre) {
        Director(theatre,{ latest(it) },{ id,n -> nameId=id; titleFrame=n },{ streetReady=true },{ failed=true })
    }
    SideEffect { director.offer(street,draw,playing) }
    val lifecycle=LocalLifecycleOwner.current.lifecycle
    DisposableEffect(director,lifecycle) {
        val observer=LifecycleEventObserver { _,e ->
            when(e) {
                Lifecycle.Event.ON_RESUME -> director.resume(true)
                Lifecycle.Event.ON_PAUSE -> director.resume(false)
                else -> Unit
            }
        }
        lifecycle.addObserver(observer)
        onDispose {
            lifecycle.removeObserver(observer)
            director.dispose()
        }
    }
    if(playing) BackHandler { director.stop("skip") }
    Box(Modifier.fillMaxSize()) {
        AndroidView(factory={ StreetSurface(it,director) }, modifier=Modifier.matchParentSize(),
            update={ it.quality=street.quality })
        if(draw==null && !failed) OpeningScreen(streetReady)
        if (draw?.meal==Meal.BREAKFAST) {
            AndroidView(factory={ TextureView(it).apply {
                isOpaque=false
                surfaceTextureListener=director
            } }, modifier=Modifier.matchParentSize())
        }
        if (failed) Box(Modifier.fillMaxSize().background(Night))
        if(draw?.meal==Meal.BREAKFAST) {
            PrepareSeal(draw.dish)
            if (!playing || nameId==draw.id) {
                PrizeLettering(draw.dish, if (playing) titleFrame else Take.LAST.toFloat())
            }
            if (playing) {
                // 热区从第一帧就可用，标签随热汽升起，避开右上方的星核。
                val ink=remember(draw.id) { Animatable(.12f) }
                LaunchedEffect(draw.id) { ink.animateTo(1f,tween(260,delayMillis=120)) }
                Row(Modifier.align(Alignment.TopStart).displayCutoutPadding().padding(start=10.dp,top=5.dp)
                    .heightIn(min=48.dp).clip(RoundedCornerShape(12.dp))
                    .clickable(role=Role.Button) { director.stop("skip") }
                    .graphicsLayer { alpha=ink.value; translationY=(1f-ink.value)*5.dp.toPx() }
                    .padding(horizontal=6.dp),verticalAlignment=Alignment.CenterVertically) {
                    Row(Modifier.background(Color(0xA70B191F),RoundedCornerShape(13.dp))
                        .padding(horizontal=11.dp,vertical=6.dp),verticalAlignment=Alignment.CenterVertically) {
                        Text("跳过动画",color=Color(0xFFFFECC9),fontSize=14.sp,fontWeight=FontWeight.Medium)
                        Spacer(Modifier.width(6.dp))
                        Canvas(Modifier.size(11.dp)) {
                            repeat(2) { i ->
                                val x=i*size.width*.44f+.08f*size.width
                                val tip=Offset(x+.38f*size.width,center.y)
                                drawLine(Gold,Offset(x,size.height*.12f),tip,1.25.dp.toPx())
                                drawLine(Gold,tip,Offset(x,size.height*.88f),1.25.dp.toPx())
                            }
                        }
                    }
                }
            }
        }
    }
}
