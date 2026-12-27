package com.suian.shiyungacha

import android.app.AlertDialog
import android.graphics.*
import android.media.MediaPlayer
import android.os.SystemClock
import android.util.Log
import android.view.*
import android.widget.FrameLayout
import android.widget.OverScroller
import androidx.compose.ui.platform.ComposeView
import kotlin.math.*

/** 滑到桌面边缘时让热区向内收，保留可见文字的点击，不侵入底部确认栏。 */
internal fun swapCenter(y:Float, top:Float, bottom:Float):Float =
    y.coerceIn(top+21f, max(top+21f, bottom-21f))

internal enum class Page {
    HOME, WAIT, OPEN, WALL, MENU, BOOK, ERROR;

    fun visible(failed:Boolean) = if(failed) ERROR else this
    val exitsOnBack get() = this==HOME || this==WAIT || this==ERROR
}
internal data class Hit(val title:String,val x:Int,val y:Int,val w:Int,val h:Int,val action:()->Unit)

internal class FeastDesk(
    val host:FeastActivity, val state:FeastSession, val film:BoardTexture?, val audio:MediaPlayer?,
    val lens:BasketLens?
):FrameLayout(host) {
    private val art=FeastArt(context)
    val trays=TraySurface(context){ reason->
        host.runOnUiThread {
            Log.e("Feast19","render error: $reason")
            fail()
        }
    }
    private val sounds=TableSounds(context)
    private var contacts=Touchdowns()
    var page:Page=when {
        host.showJournal -> Page.BOOK
        state.wall.isNotEmpty() -> Page.WALL
        host.integrated -> Page.WAIT
        else -> Page.HOME
    }
        get()=field.visible(sceneFault)
        private set
    var ready=false
        private set
    var sceneFault=false
        private set
    var scroll=0f
    var limit=0f
    private var downY=0f
    private var drag=false
    private val glide=OverScroller(context)
    private var speed:VelocityTracker?=null
    private var started=0L
    private var pausedAt=0L
    private var firstFrame=0
    var swapIndex=-1
    var oldPlate=""
    var swapAt=0L
    var noteAt=0L
    var seconds=0f
    private var book:ComposeView?=null
    private val buttons=ArrayList<Hit>()
    private var last=""
    private val actionViews=ArrayList<View>()
    private var unit=1f
    var heightDp=800f
    var enterAt=0L
    var justPicked=0L
    var tapTime=0L
    var tapX=0f
    var tapY=0f
    val quick get()=firstFrame>0
    private var origin=SystemClock.uptimeMillis()
    private fun now()=SystemClock.uptimeMillis()
    init {
        setWillNotDraw(false)
        isClickable=true
        importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_NO
        addView(trays,LayoutParams(LayoutParams.MATCH_PARENT,LayoutParams.MATCH_PARENT))
        if (page==Page.WALL) art.prime(state.wall)
        if (page==Page.BOOK) displayBook()
        else trays.prepare((state.wall+state.items.filterNot{it.key.startsWith("card_")}.map{it.key}).distinct())
    }
    fun fail(){
        if(sceneFault || host.isFinishing || host.isDestroyed)return
        sceneFault=true
        book?.visibility=GONE
        ready=false
        swapIndex=-1
        film?.stopRecording("error")
        quiet()
        // 在错误页首帧之前就撤下旧热区，避免已经排队的点击误记上一餐。
        resetScroll()
        buttons.clear()
        actionViews.forEach { it.visibility=GONE }
        trays.visibility=INVISIBLE
        film?.target?.visibility=INVISIBLE
        invalidate()
    }
    fun prepared(){
        if(ready || sceneFault || host.isFinishing || host.isDestroyed)return
        ready=true
        if(page==Page.WAIT && pausedAt==0L) open(false)
        invalidate()
    }
    fun release(){
        trays.release()
        sounds.release()
    }
    fun landed(place:Serving.Place){
        if(contacts.strike(place)) sounds.play("set",place.seat.x)
    }
    fun atRest()=when(page) { Page.HOME->210; Page.WAIT->0; else->573 }
    fun pause(){pausedAt=now()}
    fun resume(){
        if(pausedAt>0){
            val away=now()-pausedAt
            started+=away
            swapAt+=away
        }
        val wasPaused=pausedAt>0L
        pausedAt=0
        if(wasPaused && ready && page==Page.WAIT && !asking) open(false)
        invalidate()
    }
    fun action(title:String,x:Float,y:Float,w:Float,h:Float,go:()->Unit) {
        buttons.add(Hit(title,((x-w/2)*unit).roundToInt(),((y-h/2)*unit).roundToInt(),
            (w*unit).roundToInt(),(h*unit).roundToInt(),go))
    }

    // 与绘制使用相同区域。保留原生点击、键盘焦点和读屏节点；滚动不重建控件。
    private fun sync(){
        val stamp=buttons.joinToString { "${it.title}:${it.x}:${it.y}:${it.w}:${it.h}" }
        if(stamp==last)return
        last=stamp
        val visible=buttons.toList()
        post {
            if(last!=stamp)return@post
            while(actionViews.size<visible.size){
                val v=View(context).apply {
                    importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_YES
                    isClickable=true
                    isFocusable=true
                }
                actionViews.add(v)
                addView(v)
            }
            for((i,v) in actionViews.withIndex()){
                val hit=visible.getOrNull(i)
                v.visibility=if(hit==null) GONE else VISIBLE
                if(hit!=null){
                    v.contentDescription=hit.title
                    v.layoutParams=LayoutParams(hit.w,hit.h).apply { leftMargin=hit.x;topMargin=hit.y }
                    v.setOnClickListener {
                        if(stamp==last && !drag){
                            tapTime=now()
                            tapX=(hit.x+hit.w*.5f)/unit
                            tapY=(hit.y+hit.h*.5f)/unit
                            if(!host.integrated) Log.i("Feast19","tap "+hit.title+" "+now())
                            hit.action()
                            invalidate()
                        }
                    }
                }
            }
        }
    }
    private fun resetScroll(){
        glide.forceFinished(true)
        scroll=0f
        limit=0f
        last="!"
    }
    private fun displayBook() {
        // 月历是独立的原生可访问界面，不让食器层、旧热区或放映时钟盖在它上面。
        trays.visibility=GONE
        actionViews.forEach { it.visibility=GONE }
        if (book==null) {
            val history=host.journal()
            book=ComposeView(host).apply {
                setContent {
                    JournalCalendar(history, onBack={ back() },
                        onMenu=if (host.integrated && state.items.isNotEmpty()) {
                            { panel(Page.MENU) }
                        } else null)
                }
            }
            addView(book,LayoutParams(LayoutParams.MATCH_PARENT,LayoutParams.MATCH_PARENT))
        }
        book?.visibility=VISIBLE
    }

    fun panel(p:Page) {
        if(p==Page.HOME && host.integrated) {
            host.finish()
            return
        }
        if(p==Page.BOOK) displayBook()
        else if(page==Page.BOOK){
            book?.visibility=GONE
            trays.visibility=VISIBLE
            // 食单返回时复用月份和列表位置；离开食记后重新取已确认的快照。
            if(p!=Page.MENU) {
                book?.let { removeView(it) }
                book=null
            }
        }
        if(p==Page.MENU) art.prime(state.items.map{it.key})
        if(p==Page.HOME) film?.seek(210)
        page=p
        enterAt=now()
        resetScroll()
        invalidate()
    }
    private fun quiet(){
        if(audio?.isPlaying==true) audio.pause()
        audio?.seekTo(0)
    }
    fun preset(n:Int){
        if(page!=Page.HOME)return
        state.select(n)
        host.saveMeal()
        justPicked=now()
    }
    fun adjust(i:Int,d:Int){
        if(page!=Page.HOME)return
        state.adjust(i,d)
        host.saveMeal()
        justPicked=now()
    }
    private var asking=false
    private fun ask(again:()->Unit) {
        if(asking)return
        asking=true
        fun cancel(){if(page==Page.WAIT)host.finish()}
        AlertDialog.Builder(host,R.style.FeastChoiceDialog).setTitle("不同的单品不够了")
            .setMessage("要允许这一次用相同的菜品补足吗？")
            .setOnDismissListener { asking=false }
            .setOnCancelListener { cancel() }
            .setNegativeButton(if(page==Page.WAIT)"调整搭配" else "取消"){_,_->cancel()}
            .setPositiveButton("允许重复"){_,_->again()}.show()
    }
    fun open(short:Boolean,allow:Boolean=false){
        val expected=if(short)Page.WALL else if(host.integrated)Page.WAIT else Page.HOME
        if(sceneFault || !ready || swapIndex>=0 || page!=expected)return
        if(state.size==0){if(page==Page.WAIT)host.finish();return}
        if(!state.open(allow)){
            if(!allow)ask{open(short,true)}
            return
        }
        host.saveMeal()
        art.prime(state.wall)
        trays.prepare(state.wall)
        contacts=Touchdowns()
        quiet()
        page=Page.OPEN
        swapIndex=-1
        firstFrame=if(short && film!=null) 431 else 0
        film?.startRecording()
        film?.seek(firstFrame)
        resetScroll()
        audio?.seekTo(firstFrame.toLong()*1000L/60L,MediaPlayer.SEEK_CLOSEST)
        audio?.start()
        started=now()
        if(!host.integrated) Log.i("Feast19","play $firstFrame $started "+state.wall.joinToString())
        invalidate()
    }
    fun skip(){
        if(page!=Page.OPEN)return
        quiet()
        film?.stopRecording("skip")
        finishShow()
    }
    private fun finishShow() {
        page=Page.WALL
        enterAt=now()
        film?.stopRecording("complete")
        film?.seek(573)
        last="!"
        invalidate()
    }
    fun swap(i:Int,allow:Boolean=false) {
        if(page!=Page.WALL || swapIndex>=0 || !state.canSwap(i))return
        val old=state.wall[i]
        if(!state.swap(i,allow)){
            if(!allow)ask { swap(i,true) }
            return
        }
        oldPlate=old
        swapIndex=i
        glide.forceFinished(true)
        art.prime(listOf(oldPlate,state.wall[i]))
        trays.prepare(listOf(state.wall[i]))
        contacts=Touchdowns()
        sounds.play("lift",PlaceSettings(state.size,heightDp).seat(i,scroll).x)
        swapAt=now()
        last="!"
        host.saveMeal()
        if(!host.integrated) Log.i("Feast19","swap $i $old -> "+state.wall[i])
    }
    fun confirm(){
        if(page!=Page.WALL || swapIndex>=0)return
        val meal=state.accept()
        host.saveMeal(meal)
        quiet()
        noteAt=now()
        panel(Page.HOME)
        if(!host.integrated) Log.i("Feast19","saved "+meal.joinToString())
    }
    fun back():Boolean{
        if(page.exitsOnBack)return false
        when(page){
            Page.OPEN ->skip()
            Page.WALL -> {
                if(swapIndex>=0)return true
                val choice=AlertDialog.Builder(host,R.style.FeastChoiceDialog).setTitle("放弃这次搭配？")
                    .setMessage("这餐不会写进食记。")
                    .setNegativeButton("接着选",null)
                    .setPositiveButton("放弃"){_,_->
                        if(page!=Page.WALL)return@setPositiveButton
                        state.discard()
                        host.saveMeal()
                        quiet()
                        panel(Page.HOME)
                    }
                if(host.integrated) choice.setNeutralButton("留到稍后"){_,_->host.finish()}
                choice.show()
            }
            Page.MENU ->panel(if(host.integrated) Page.BOOK else Page.HOME)
            else ->panel(Page.HOME)
        }
        return true
    }

    override fun onInterceptTouchEvent(e:MotionEvent):Boolean {
        if(page==Page.BOOK)return false
        if(e.actionMasked==MotionEvent.ACTION_DOWN){
            downY=e.y
            drag=false
            glide.forceFinished(true)
            speed?.recycle()
            speed=VelocityTracker.obtain()
        }
        speed?.addMovement(e)
        if(limit>0 && swapIndex<0 && page!=Page.OPEN && e.actionMasked==MotionEvent.ACTION_MOVE && abs(e.y-downY)>7f*unit){
            drag=true
        }
        return drag
    }
    override fun onTouchEvent(e:MotionEvent):Boolean {
        // 在两列之间按下时，后续移动直接交给画布，不再经过子按钮拦截。
        speed?.addMovement(e)
        if(!drag && limit>0 && swapIndex<0 && page!=Page.OPEN && e.actionMasked==MotionEvent.ACTION_MOVE &&
            abs(e.y-downY)>7f*unit) drag=true
        if(!drag)return true
        if(e.actionMasked==MotionEvent.ACTION_MOVE) {
            scroll=(scroll+(downY-e.y)/unit).coerceIn(0f,limit)
            downY=e.y
            invalidate()
        } else if(e.actionMasked==MotionEvent.ACTION_UP) {
            speed?.computeCurrentVelocity(1000)
            val v=-(speed?.yVelocity ?:0f)/unit
            glide.fling(0,scroll.roundToInt(),0,v.toInt(),0,0,0,limit.roundToInt())
            invalidate()
        }
        return true
    }
    override fun onDraw(canvas:Canvas) {
        if(page==Page.BOOK)return
        val time=if(pausedAt>0L)pausedAt else now()
        seconds=(time-origin)/1000f
        unit=width/360f
        if (unit<=0f)return
        heightDp=height/unit
        buttons.clear()
        if(glide.computeScrollOffset())scroll=glide.currY.toFloat()
        if(swapIndex>=0 && time-swapAt>=TableService.exchangeMs)swapIndex=-1
        val frame=firstFrame+(time-started)*.06f
        val elapsed=if(lens!=null)(frame-lens.reveal)/.06f else (time-started).toFloat()
        if(page==Page.OPEN) {
            film?.seek(frame.toInt().coerceIn(0,573))
            if(elapsed>=TableService.span(state.size))finishShow()
        }
        val s=canvas.save()
        canvas.scale(unit,unit)
        val home=page!=Page.WALL && page!=Page.OPEN
        film?.target?.translationY=if(home) -min(height*.35f,290f*unit) else 0f
        art.paint(canvas,this,time,frame,elapsed)
        canvas.restoreToCount(s)
        sync()
        if(!sceneFault && pausedAt==0L && isAttachedToWindow) {
            if(page==Page.OPEN || swapIndex>=0 || !glide.isFinished || time-enterAt<700 || time-justPicked<520 || time-tapTime<400)
                postInvalidateOnAnimation()
            else postInvalidateDelayed(46)
        }
    }
}
