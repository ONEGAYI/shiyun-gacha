package com.suian.shiyungacha

import android.content.Context
import android.media.MediaPlayer
import android.os.Bundle
import android.util.Log
import android.view.WindowManager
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
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.contentDescription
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
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        WindowCompat.getInsetsController(window,window.decorView).apply {
            systemBarsBehavior=WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
            hide(WindowInsetsCompat.Type.systemBars())
        }
        val clock=BoardTiming(assets.open("animatic/timing.csv").bufferedReader().use { it.readText() })
        val proof=ProofFrames.take(this,clock)
        setContent { BoardScreen(clock,proof) { finish() } }
    }
}

private class ScreeningRoom(
    context:Context, val clock:BoardTiming, plate:PrizePlate, proof:ProofFrames?, done:()->Unit,
):Runnable {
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
    private val audio=if(proof==null) checkNotNull(MediaPlayer.create(context,R.raw.board_mix)) else null
    val view=BoardTexture(context,clock,plate,proof,::present,done) {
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

    fun resume() { active=true }
    fun suspendScreen() { active=false; pause() }

    fun play(from:Int=cursor) {
        if (!ready || playing || !active || failed || audio==null) return
        firstUpdate=view.updates
        start=if(from>=clock.last) 0 else from
        cursor=start
        view.seek(start)
        audio.seekTo(start*1000L/BoardTiming.FPS,MediaPlayer.SEEK_CLOSEST)
        audio.start()
        origin=System.nanoTime()
        playing=true
        Log.i("ShiyunBoard","start $start")
        view.postOnAnimation(this)
    }

    override fun run() {
        if (!playing) return
        val elapsed=System.nanoTime()-origin
        cursor=clock.advance(start,elapsed)
        view.seek(cursor)
        if (elapsed>=clock.durationMs*1_000_000L-start*1_000_000_000L/BoardTiming.FPS) {
            playing=false
            audio?.pause()
            cursor=clock.last
            view.seek(cursor)
            Log.i("ShiyunBoard","end $cursor, submitted=$shown updates=${view.updates-firstUpdate}")
        } else view.postOnAnimation(this)
    }

    fun pause() {
        if (!playing) return
        playing=false
        view.removeCallbacks(this)
        audio?.pause()
        cursor=shown
        view.seek(cursor)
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
        audio?.release()
        view.release()
    }
}

private val DeskInk=Color(0xFF0D171D)
private val DeskGold=Color(0xFFF9D58E)
private val Pearl=Color(0xFFFFF2D3)

@Composable
private fun BoardScreen(clock:BoardTiming,proof:ProofFrames?,done:()->Unit) {
    val context=LocalContext.current
    val plate=rememberPrizePlate("茶叶蛋",WIDTH,HEIGHT)
    val room=remember(clock,proof) { ScreeningRoom(context,clock,plate,proof,done) }
    DisposableEffect(room) { onDispose { room.close() } }
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) { room.suspendScreen() }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { room.resume() }
    MaterialTheme(colorScheme=darkColorScheme(primary=DeskGold,onPrimary=DeskInk,surface=DeskInk,onSurface=Pearl)) {
        BoxWithConstraints(Modifier.fillMaxSize().background(DeskInk),contentAlignment=Alignment.Center) {
            val controls=proof==null && room.ready && !room.playing && !room.failed
            val space=if(controls) 152.dp else 0.dp
            val scale=if(controls) ((maxHeight-space)/maxHeight).coerceIn(.1f,1f) else 1f
            // 只在停住看分镜时给控制条让位，不重建交换链，不遮盖底的最后一眼。
            Box(Modifier.fillMaxSize().graphicsLayer {
                scaleX=scale; scaleY=scale
                translationY=-space.toPx()/2f
            },contentAlignment=Alignment.Center) {
                Box(Modifier.aspectRatio(.45f).clipToBounds()) {
                    AndroidView(factory={ room.view },modifier=Modifier.fillMaxSize())
                    if (proof==null) {
                        PrizeLettering("茶叶蛋",clock.source(room.shown.toFloat()))
                        Box(Modifier.fillMaxSize().clickable(enabled=room.ready,
                            onClickLabel=if(room.playing) "暂停分镜" else "放映分镜") {
                            if (room.playing) room.pause() else room.play()
                        })
                    }
                }
            }
            if (controls) Desk(room,Modifier.align(Alignment.BottomCenter).height(space))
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
private fun Desk(room:ScreeningRoom,modifier:Modifier) {
    val clock=room.clock
    val f=room.cursor
    val name=when {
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
        Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
            Text("分镜 15   /   $name",color=Pearl,fontSize=15.sp)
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
