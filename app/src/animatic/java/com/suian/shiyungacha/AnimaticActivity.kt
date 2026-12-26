package com.suian.shiyungacha

import android.content.Context
import android.graphics.BitmapFactory
import android.media.MediaPlayer
import android.os.Bundle
import android.util.Log
import android.view.WindowManager
import android.view.Choreographer
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.Lifecycle
import java.util.Locale
import kotlin.math.roundToInt

class AnimaticActivity:ComponentActivity() {
    override fun onCreate(savedInstanceState:Bundle?) {
        val entered=System.nanoTime()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        WindowCompat.getInsetsController(window,window.decorView).apply {
            systemBarsBehavior=WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
        val trio=assets.list("triptych")?.contains("take1.csv")==true
        val initial=BoardChoice.select(trio,intent.getIntExtra("take",1))
        fun clock(choice:BoardChoice)=BoardTiming(
            assets.open(choice.sheet).bufferedReader().use { it.readText() },choice)
        val first=clock(initial)
        val proof=ProofFrames.take(this,first)
        val meter=if(proof==null && initial.id==1) BoardProbe.open(window,entered) else null
        setContent {
            var choice by remember { mutableStateOf(initial) }
            key(choice) {
                val timing=remember { if(choice==initial) first else clock(choice) }
                BoardScreen(timing,proof,if(choice==initial) meter else null,{ choice=it }) { finish() }
            }
        }
    }
}

private class ScreeningRoom(
    context:Context, val clock:BoardTiming, plate:PrizePlate, proof:ProofFrames?, private val meter:BoardProbe?, done:()->Unit,
):Runnable,Choreographer.FrameCallback {
    private val mode=meter?.request?.mode ?: if(clock.choice.id==0) PathMode.BASE else PathMode.LOCKED
    private val vsync=Choreographer.getInstance()
    private val pacer=LockedBeat(clock.last)
    // 用布景阶段的 vsync 估计真实拍长；重播沿用上一轮最后六拍。不为采样推迟开播。
    private val survey=LongArray(6)
    private var samples=0
    private fun observe(at:Long) {
        if (samples==survey.size) survey.copyInto(survey,0,1)
        else samples++
        survey[samples-1]=at
    }

    fun prime() {
        if (mode==PathMode.LOCKED && audio!=null && !playing) {
            vsync.removeFrameCallback(this)
            samples=0
            vsync.postFrameCallback(this)
        }
    }
    var playing by mutableStateOf(false)
        private set
    var ready by mutableStateOf(false)
        private set
    var failed by mutableStateOf(false)
        private set
    var shown by mutableIntStateOf(0)
        private set
    var cursor by mutableIntStateOf(0)
        private set
    private var origin=0L
    private var start=0
    private var active=true
    private var firstUpdate=0
    private val audio=if (proof!=null) null else clock.choice.sound?.let { name ->
        context.assets.openFd(name).use { fd ->
            MediaPlayer().apply {
                setDataSource(fd.fileDescriptor,fd.startOffset,fd.length)
                prepare()
            }
        }
    } ?: checkNotNull(MediaPlayer.create(context,R.raw.board_mix))
    val view=BoardTexture(context,clock,plate,proof,meter,mode,::present,done) {
        pause()
        failed=true
    }

    private fun present(f:Int) {
        shown=f
        if (!ready) {
            ready=true
            if (active) play(0)
        }
    }

    fun resume() {
        if (!active) {
            active=true
            prime()
        }
    }
    fun suspendScreen() {
        active=false
        pause()
        vsync.removeFrameCallback(this)
    }

    fun play(from:Int=cursor) {
        if (!ready || playing || !active || failed || audio==null) return
        firstUpdate=view.updates
        start=if(from>=clock.last) 0 else from
        cursor=start
        meter?.arm(start,view.target)
        view.seek(start)
        audio.seekTo(start*1000L/BoardTiming.FPS,MediaPlayer.SEEK_CLOSEST)
        playing=true
        Log.i("ShiyunBoard","start $start")
        if(mode==PathMode.BASE) {
            audio.start()
            origin=System.nanoTime()
            meter?.current?.base=origin
            view.target.postOnAnimation(this)
        } else {
            vsync.removeFrameCallback(this)
            pacer.reset(start)
            if (mode==PathMode.LOCKED) {
                for(i in 0 until samples) {
                    pacer.warm(survey[i])
                    meter?.current?.warm?.put(survey[i],i)
                }
            }
            origin=0L
            vsync.postFrameCallback(this)
        }
    }

    override fun run() {
        if (!playing) return
        val now=System.nanoTime()
        val elapsed=now-origin
        val finished=elapsed>=clock.durationMs*1_000_000L-start*1_000_000_000L/BoardTiming.FPS
        tick(now,clock.advance(start,elapsed),finished)
    }

    override fun doFrame(frameTimeNanos:Long) {
        if (mode==PathMode.LOCKED) observe(frameTimeNanos)
        if (!playing) {
            if(active && !failed && samples in 1 until survey.size) vsync.postFrameCallback(this)
            return
        }
        if (origin==0L) {
            origin=frameTimeNanos
            meter?.current?.base=origin
            audio?.start()
        }
        val elapsed=frameTimeNanos-origin
        tick(frameTimeNanos,pacer.advance(elapsed),pacer.finished(elapsed))
    }

    private fun tick(time:Long,frame:Int,finished:Boolean) {
        cursor=frame
        meter?.current?.driver?.put(time,cursor,System.nanoTime())
        view.seek(cursor)
        if (finished) {
            playing=false
            audio?.pause()
            cursor=clock.last
            view.seek(cursor)
            meter?.finish(view,time,shown,view.updates-firstUpdate) {
                if(active && !playing && cursor==clock.last && view.target.isAttachedToWindow) play()
            }
            Log.i("ShiyunBoard","end $cursor, submitted=$shown updates=${view.updates-firstUpdate}")
        } else if(mode==PathMode.BASE) view.target.postOnAnimation(this)
        else vsync.postFrameCallback(this)
    }

    fun pause() {
        if (!playing) return
        playing=false
        view.target.removeCallbacks(this)
        vsync.removeFrameCallback(this)
        audio?.pause()
        cursor=shown
        view.seek(cursor)
        meter?.cancel()
        if(meter?.request?.witness==true) view.reprint()
        Log.i("ShiyunBoard","pause $cursor")
    }

    fun scrub(to:Int) {
        pause()
        cursor=to.coerceIn(0,clock.last)
        Log.i("ShiyunBoard","seek $cursor")
        view.seek(cursor)
    }

    fun close() {
        pause()
        meter?.cancel()
        vsync.removeFrameCallback(this)
        audio?.release()
        view.release()
    }
}

private val DeskInk=Color(0xFF0D171D)
private val DeskGold=Color(0xFFF9D58E)
private val Pearl=Color(0xFFFFF2D3)

@Composable
private fun BoardScreen(clock:BoardTiming,proof:ProofFrames?,meter:BoardProbe?,choose:(BoardChoice)->Unit,done:()->Unit) {
    val context=LocalContext.current
    val ink=remember(clock) {
        if(clock.choice.id<2) null else
            context.assets.open("triptych/title${clock.choice.id}.png").use {
                checkNotNull(BitmapFactory.decodeStream(it)).asImageBitmap()
            }
    }
    PrepareSeal(clock.choice.dish)
    val plate=rememberPrizePlate(clock.choice.dish,WIDTH,HEIGHT,ink)
    val room=remember(clock,proof) { ScreeningRoom(context,clock,plate,proof,meter,done) }
    DisposableEffect(room) {
        room.prime()
        onDispose { room.close() }
    }
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) { room.suspendScreen() }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { room.resume() }
    MaterialTheme(colorScheme=darkColorScheme(primary=DeskGold,onPrimary=DeskInk,surface=DeskInk,onSurface=Pearl)) {
        BoxWithConstraints(Modifier.fillMaxSize().background(DeskInk),contentAlignment=Alignment.Center) {
            val controls=proof==null && room.ready && !room.playing && !room.failed
            val space=if(!controls) 0.dp else if (clock.choice.id==0) 152.dp else 198.dp
            val scale=if(controls) ((maxHeight-space)/maxHeight).coerceIn(.1f,1f) else 1f
            // 只在停住看分镜时给控制条让位，不重建交换链，不遮盖底的最后一眼。
            Box(Modifier.fillMaxSize().graphicsLayer {
                scaleX=scale; scaleY=scale
                translationY=-space.toPx()/2f
            },contentAlignment=Alignment.Center) {
                Box(Modifier.aspectRatio(.45f).clipToBounds()) {
                    AndroidView(factory={ room.view.target },modifier=Modifier.fillMaxSize())
                    if (proof==null) {
                        val source=clock.source(room.shown.toFloat())
                        PrizeLettering(clock.choice.dish,source,ink,clock.sealFrame(room.shown))
                        Box(Modifier.fillMaxSize().semantics {
                            if(source>=plate.title) contentDescription=clock.choice.dish
                        }.clickable(enabled=room.ready,
                            onClickLabel=if(room.playing) "暂停分镜" else "放映分镜") {
                            if (room.playing) room.pause() else room.play()
                        })
                    }
                }
            }
            if (controls) Desk(room,choose,Modifier.align(Alignment.BottomCenter).height(space))
            if (room.failed || !room.ready && proof==null) {
                Box(Modifier.fillMaxSize().background(DeskInk),contentAlignment=Alignment.Center) {
                    Text(if(room.failed) "未能启动 3D 舞台" else "一桌山河   /   正在布景",
                        color=Pearl,fontFamily=FontFamily.Serif,fontSize=17.sp)
                }
            }
        }
    }
}

@Composable
private fun Desk(room:ScreeningRoom,choose:(BoardChoice)->Unit,modifier:Modifier) {
    val clock=room.clock
    val f=room.cursor
    val name=when {
        clock.choice.id!=0 && f<clock.frame("drop") -> "执筷"
        f<clock.frame("sky") -> "起势"
        f<clock.frame("island") -> "破云"
        f<clock.frame("dive") -> "湖心岛"
        f<clock.frame("handle") -> "俯冲"
        f<clock.frame("glass") -> "触梁"
        f<clock.frame("slip") -> "自救"
        f<clock.frame("peek") -> "揭晓"
        else -> "偷看"
    }
    Column(modifier.fillMaxWidth().widthIn(max=500.dp).padding(horizontal=14.dp),
        verticalArrangement=Arrangement.Center) {
        if (clock.choice.id!=0) Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            for (cut in BoardChoice.entries.drop(1)) {
                val active=clock.choice==cut
                TextButton(onClick={ if(!active) choose(cut) },modifier=Modifier.semantics { selected=active },
                        contentPadding=PaddingValues(horizontal=5.dp)) {
                    Text("16.${cut.id}  ${cut.dish}",color=if(active) DeskGold else Pearl,
                        fontSize=13.sp,maxLines=1)
                }
            }
        }
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            val title=if(clock.choice.id==0) "分镜 15" else clock.choice.title
            Text("$title   /   $name",color=Pearl,fontSize=15.sp,maxLines=1)
            Text(String.format(Locale.ROOT,"%05.2f s    F%03d",f/60f,f),color=DeskGold,
                fontFamily=FontFamily.Monospace,fontSize=14.sp)
        }
        Slider(value=f.toFloat(),onValueChange={ room.scrub(it.roundToInt()) },
            modifier=Modifier.semantics { contentDescription="放映位置" },
            valueRange=0f..clock.last.toFloat())
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween,
            verticalAlignment=Alignment.CenterVertically) {
            fun jump(name:String) = room.scrub(clock.frame(name))
            @Composable fun key(label:String, action:()->Unit) {
                TextButton(onClick=action,contentPadding=PaddingValues(horizontal=4.dp)) {
                    Text(label,color=Pearl,fontSize=14.sp,maxLines=1)
                }
            }
            key("湖心") { jump("island") }
            key("上一帧") { room.scrub(f-1) }
            Button(onClick={ room.play() },contentPadding=PaddingValues(horizontal=18.dp)) {
                Text(if (f==clock.last) "重播" else "继续")
            }
            key("下一帧") { room.scrub(f+1) }
            key("偷看") { jump("peek") }
        }
    }
}
