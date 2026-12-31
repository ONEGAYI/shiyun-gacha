package com.suian.shiyungacha

import android.app.AlertDialog
import android.graphics.*
import android.media.MediaPlayer
import android.os.SystemClock
import android.util.Log
import android.view.*
import android.widget.FrameLayout
import android.widget.OverScroller
import android.widget.Toast
import androidx.compose.ui.platform.ComposeView
import kotlin.math.*

internal data class Hit(val title:String,val x:Int,val y:Int,val w:Int,val h:Int,val action:(()->Unit)?)

internal class FeastDesk(
    val host:FeastActivity, val state:FeastSession, val film:BoardTexture?,
    val lens:BasketLens?, effects:Boolean, private var stage:FamilyStage?
):FrameLayout(host) {
    private val audio get()=host.audio
    private val table=host.table
    val bill get()=table?.bill
    private val art=FeastArt(context, table?.library)
    val trays=TraySurface(context, table?.library){ reason->
        host.runOnUiThread {
            Log.e("Feast19","render error: $reason")
            fail()
        }
    }
    private val sounds=if(effects) TableSounds(context) else null
    private var contacts=Touchdowns()
    var page:Page=Page.start(table?.reveal==true,state.wall.isNotEmpty())
        get()=field.visible(sceneFault)
        private set
    val mode get()=wallMode(page,swapIndex,table?.stamp)
    val canRestore get()=mode==WallMode.PENDING && table?.canRestore==true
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
    private val clock=DeskClock(SystemClock::uptimeMillis)
    private var resumeTrack=false
    private val trackPosition={ audio?.currentPosition ?: -1 }
    private var show=showing(false)
    private fun showing(short:Boolean)=DeskShow(short,lens?.reveal,stage?.scene)
    val activeStage get()=if(page==Page.OPEN && show.scene!=null) stage else null
    var swapIndex=-1
    var oldPlate=""
    var oldLine:WallLine?=null
        private set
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
    var tap=DeskTap("",0f,0f,0L)
        private set
    val quick get()=show.short
    private var origin=SystemClock.uptimeMillis()
    private fun now()=clock.now()
    init {
        setWillNotDraw(false)
        isClickable=true
        importantForAccessibility=IMPORTANT_FOR_ACCESSIBILITY_NO
        addView(trays,LayoutParams(LayoutParams.MATCH_PARENT,LayoutParams.MATCH_PARENT))
        if (page==Page.WALL) art.prime(state.wall)
        trays.prepare((state.wall+state.items.filterNot{DishCard.title(it.key)!=null}.map{it.key}).distinct())
    }
    fun fail(){
        if(sceneFault || host.isFinishing || host.isDestroyed)return
        prompt?.dismiss()
        closeStage("error")
        sceneFault=true
        book?.let { removeView(it) }
        book=null
        ready=false
        swapIndex=-1
        film?.stopRecording("error")
        quiet()
        // 在错误页首帧之前就撤下旧热区，避免已经排队的点击误记上一餐。
        resetScroll()
        trays.visibility=INVISIBLE
        film?.target?.visibility=INVISIBLE
        invalidate()
    }
    fun prepared(){
        if(ready || sceneFault || host.isFinishing || host.isDestroyed)return
        ready=true
        if(page==Page.WAIT && !clock.paused) open(false)
        invalidate()
    }
    fun release(){
        prompt?.dismiss()
        closeStage("cancel")
        trays.release()
        sounds?.release()
    }
    private fun alignAudio() {
        val player=audio ?: return
        if(activeStage!=null) show.align(now()-started,player.currentPosition,player.duration)
    }
    private fun traceScene(event:String) {
        val active=stage ?: return
        val raw=if(page==Page.OPEN) now()-started else 0L
        Log.i("Feast19","scene $event meal=${active.scene.folder} version=${active.scene.version} track=${active.track ?: "mute"} "+
            "uptimeMs=${SystemClock.uptimeMillis()} elapsedMs=${show.current(raw)} positionMs=${trackPosition()} rawMs=$raw")
    }
    private fun closeStage(reason:String) {
        val active=stage ?: return
        traceScene(reason)
        active.release(reason)
        stage=null
        resumeTrack=false
        host.releaseTrack()
    }
    fun landed(place:Serving.Place){
        if(contacts.strike(place)) sounds?.play("set",place.seat.x)
    }
    fun atRest()=when(page) { Page.HOME->210; Page.WAIT->0; else->573 }
    fun pause(){
        clock.pause()
        activeStage?.stop("cancel")
        glide.forceFinished(true)
        resumeTrack=audio?.isPlaying==true
        if(resumeTrack) audio?.pause()
        if(activeStage!=null) traceScene("pause")
        sounds?.pause()
    }
    fun resume(){
        if(clock.paused){
            clock.resume()
            sounds?.resume()
            if(resumeTrack && !sceneFault) {
                audio?.start()
                alignAudio()
            }
            if(activeStage!=null) traceScene("resume")
            resumeTrack=false
            if(ready && page==Page.WAIT) open(false)
        }
        invalidate()
    }
    fun action(title:String,x:Float,y:Float,w:Float,h:Float,go:(()->Unit)?=null) {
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
                    if(hit.action==null) {
                        v.setOnClickListener(null)
                        v.isClickable=false
                        continue
                    }
                    v.isClickable=true
                    v.setOnClickListener {
                        if(stamp==last && !drag && !clock.paused && !host.isFinishing && prompt==null){
                            val x=(hit.x+hit.w*.5f)/unit
                            val y=(hit.y+hit.h*.5f)/unit
                            if(tap.blocks(hit.title,x,y,now()))return@setOnClickListener
                            tap=DeskTap(hit.title,x,y,now())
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
        clearActions()
    }
    private fun clearActions(){
        last="!"
        buttons.clear()
        actionViews.forEach { it.visibility=GONE }
    }
    private fun displayBook() {
        // 月历是独立的原生可访问界面，不让食器层、旧热区或放映时钟盖在它上面。
        trays.submit(emptyList(),heightDp,0f,heightDp)
        trays.visibility=GONE
        clearActions()
        quiet()
        if (book==null) {
            val history=host.journal()
            book=ComposeView(host).apply {
                setContent {
                    JournalCalendar(history, onBack={ back() }, ledger=host.ledger, receipt=table?.stamp)
                }
            }
            addView(book,LayoutParams(LayoutParams.MATCH_PARENT,LayoutParams.MATCH_PARENT))
        }
        book?.visibility=VISIBLE
    }

    fun panel(p:Page) {
        if(p==Page.BOOK && host.integrated && mode!=WallMode.CONFIRMED)return
        if(p==Page.HOME && host.integrated) {
            host.finish()
            return
        }
        if(p==Page.BOOK) displayBook()
        else if(page==Page.BOOK){
            book?.let { removeView(it) }
            book=null
            trays.visibility=VISIBLE
        }
        if(p==Page.MENU) art.prime(state.items.map{it.key})
        if(p==Page.HOME) film?.seek(210)
        page=p
        enterAt=now()
        if(host.integrated && (p==Page.BOOK || p==Page.WALL)){
            glide.forceFinished(true)
            clearActions()
        } else resetScroll()
        invalidate()
    }
    private fun quiet(){
        resumeTrack=false
        val player=audio ?: return
        if(player.isPlaying) player.pause()
        player.seekTo(0)
    }
    fun preset(n:Int){
        if(page!=Page.HOME)return
        state.select(n)
        host.saveScreening()
        justPicked=now()
    }
    fun adjust(i:Int,d:Int){
        if(page!=Page.HOME)return
        state.adjust(i,d)
        host.saveScreening()
        justPicked=now()
    }
    private var prompt:AlertDialog?=null
    private fun showChoice(dialog:AlertDialog) {
        prompt=dialog
        dialog.setOnDismissListener { if(prompt===dialog)prompt=null }
        dialog.show()
    }

    private fun failed(){
        Toast.makeText(host,"没能保存，原桌还在，请重试",Toast.LENGTH_SHORT).show()
    }

    // 只有引擎报出实际缺额，才可在这一次请求重复。取消或系统返回不改原桌。
    private fun ask(shortage:Shortage?,again:()->Unit) {
        if(prompt!=null)return
        val repeat=shortage?.mayRepeat ?: true
        val needsPrice=shortage?.needsPricing==true
        val message=shortage?.message ?: "要允许这一次用相同的菜品补足吗？"
        val dialog=AlertDialog.Builder(host,R.style.FeastChoiceDialog)
            .setTitle(when {
                repeat -> "不同的菜不够了"
                needsPrice -> "有菜还没标价"
                else -> "这餐配不齐"
            })
            .setMessage(if(needsPrice)"$message\n点「调整搭配」可补价或修改预算。" else message)
            .setNegativeButton("取消",null)
        if(repeat)dialog.setPositiveButton(if(host.integrated)"这次允许重复" else "允许重复"){_,_->again()}
        if(table!=null)dialog.setNeutralButton("调整搭配"){_,_->
            if(mode==WallMode.PENDING){
                table.adjust()
                host.finish()
            }
        }
        showChoice(dialog.create())
    }

    fun open(short:Boolean,allow:Boolean=false){
        val expected=if(short)Page.WALL else if(host.integrated)Page.WAIT else Page.HOME
        if(!ready || page!=expected || short && mode!=WallMode.PENDING)return
        if(table==null){
            if(state.size==0)return
            if(!state.open(allow)){
                if(!allow)ask(null){open(short,true)}
                return
            }
            host.saveScreening()
        }else if(short){
            if(!allow)table.shortage()?.let { shortage ->
                ask(shortage){open(true,true)}
                return
            }
            if(!table.redraw(allow))return failed()
        }
        // 家庭版首次开席由 serve 提前存好。这里及 skip 一律只读该次结果。
        table?.reveal=false
        art.prime(state.wall)
        trays.prepare(state.wall)
        contacts=Touchdowns()
        if(!host.integrated) quiet()
        page=Page.OPEN
        show=showing(short)
        film?.startRecording()
        film?.seek(show.firstFrame)
        resetScroll()
        activeStage?.start(width, height)
        if(show.playTrack){
            // 家庭场景只演一次，准备好的播放器就在首样本，不在开演前重复异步 seek。
            if(!host.integrated) audio?.seekTo(show.firstFrame.toLong()*1000L/60L,MediaPlayer.SEEK_CLOSEST)
            audio?.start()
        }
        started=now()
        alignAudio()
        traceScene("start")
        if(!host.integrated) Log.i("Feast19","play ${show.firstFrame} $started "+state.wall.joinToString())
        invalidate()
    }
    fun skip(){
        if(page!=Page.OPEN && page!=Page.WAIT)return
        table?.reveal=false
        if(!host.integrated) quiet()
        resetScroll()
        finishShow("skip")
    }
    private fun finishShow(reason:String="complete") {
        closeStage(reason)
        page=Page.WALL
        enterAt=now()
        film?.stopRecording(reason)
        film?.seek(573)
        last="!"
        invalidate()
    }
    fun swap(i:Int,allow:Boolean=false) {
        if(mode!=WallMode.PENDING || !state.canSwap(i))return
        if(!allow)table?.shortage(i)?.let { shortage ->
            ask(shortage){swap(i,true)}
            return
        }
        exchange(i) {
            if(table!=null)table.swap(i,allow)
            else if(state.swap(i,allow)){
                host.saveScreening()
                true
            }else{
                if(!allow)ask(null){swap(i,true)}
                false
            }
        }
    }
    fun changeVariant(i:Int) {
        if(mode!=WallMode.PENDING || table==null || !state.canChangeVariant(i))return
        exchange(i){table.changeVariant(i)}
    }
    private fun exchange(i:Int,replace:()->Boolean) {
        val old=state.wall[i]
        val line=state.lines.getOrNull(i)
        if(!replace()){
            if(table!=null)failed()
            return
        }
        oldPlate=old
        oldLine=line
        swapIndex=i
        clearActions()
        glide.forceFinished(true)
        art.prime(listOf(oldPlate,state.wall[i]))
        trays.prepare(listOf(state.wall[i]))
        contacts=Touchdowns()
        sounds?.play("lift",PlaceSettings(state.size,heightDp).seat(i,scroll).x)
        swapAt=now()
        if(!host.integrated) Log.i("Feast19","swap $i $old -> "+state.wall[i])
        invalidate()
    }
    fun details(i:Int) {
        if(mode==WallMode.LOCKED || prompt!=null)return
        val line=state.lines.getOrNull(i) ?: return
        val seat=line.seat
        showChoice(AlertDialog.Builder(host,R.style.FeastChoiceDialog)
            .setTitle("第${i+1}份")
            .setMessage(listOfNotNull(seat.name,seat.category,seat.variantLabel,"单价：${line.price}").joinToString("\n"))
            .setPositiveButton("关闭",null).create())
    }
    fun editPayment() {
        if(mode!=WallMode.PENDING || table==null || prompt!=null)return
        showChoice(paymentDialog(host,table.bill){ amount -> confirm(amount) })
    }
    fun confirm(actualFen:Long?=bill?.estimatedFen):Boolean {
        if(mode!=WallMode.PENDING || host.isFinishing || host.isDestroyed)return false
        if(table!=null){
            if(!table.confirm(actualFen)){
                failed()
                return false
            }
            quiet()
            clearActions()
            announceForAccessibility("这餐已定，已记入食记。可撤销或看食记")
            invalidate()
            return true
        }
        val meal=state.accept()
        host.saveScreening(meal)
        quiet()
        noteAt=now()
        panel(Page.HOME)
        Log.i("Feast19","saved "+meal.joinToString())
        return true
    }

    fun undoConfirm(){
        if(mode!=WallMode.CONFIRMED || table==null)return
        if(!table.undoConfirm())return failed()
        refreshWall()
        announceForAccessibility("已撤销，回到待选")
    }
    fun restore(){
        if(!canRestore || table==null)return
        if(!table.restore())return failed()
        scroll=0f
        refreshWall()
        announceForAccessibility("已恢复上一桌")
    }
    private fun refreshWall(){
        glide.forceFinished(true)
        clearActions()
        art.prime(state.wall)
        trays.prepare(state.wall)
        invalidate()
    }

    fun back():Boolean{
        when(page.back(host.integrated)){
            DeskBack.EXIT ->return false
            DeskBack.SKIP ->skip()
            DeskBack.HOME ->panel(Page.HOME)
            DeskBack.RECEIPT ->{
                if(table?.refresh()!=true)host.finish()
                else {
                    panel(Page.WALL)
                    refreshWall()
                }
            }
            DeskBack.DISCARD_PROMPT -> {
                if(swapIndex>=0)return true
                AlertDialog.Builder(host,R.style.FeastChoiceDialog).setTitle("放弃这次搭配？")
                    .setMessage("这餐不会写进食记。")
                    .setNegativeButton("接着选",null)
                    .setPositiveButton("放弃"){_,_->
                        if(page!=Page.WALL)return@setPositiveButton
                        state.discard()
                        host.saveScreening()
                        quiet()
                        panel(Page.HOME)
                    }.show()
            }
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
        if(page==Page.BOOK)return false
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
            drag=false
            speed?.computeCurrentVelocity(1000)
            val v=-(speed?.yVelocity ?:0f)/unit
            glide.fling(0,scroll.roundToInt(),0,v.toInt(),0,0,0,limit.roundToInt())
            invalidate()
        } else if(e.actionMasked==MotionEvent.ACTION_CANCEL) drag=false
        return true
    }
    override fun onDraw(canvas:Canvas) {
        if(page==Page.BOOK)return
        val time=now()
        seconds=(time-origin)/1000f
        unit=width/360f
        if (unit<=0f)return
        heightDp=height/unit
        buttons.clear()
        if(glide.computeScrollOffset())scroll=glide.currY.toFloat()
        if(swapIndex>=0 && time-swapAt>=TableService.exchangeMs)swapIndex=-1
        val raw=time-started
        val pending=show.aligning
        val play=if(page==Page.OPEN && !clock.paused) show.tick(raw,trackPosition) else show.current(raw)
        if(pending && !show.aligning) traceScene("anchor")
        val frame=show.frame(play)
        val elapsed=show.elapsed(play)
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
        if(!sceneFault && !clock.paused && isAttachedToWindow) {
            if(page==Page.OPEN || swapIndex>=0 || !glide.isFinished || time-enterAt<700 || time-justPicked<520 || time-tap.at<400)
                postInvalidateOnAnimation()
            else postInvalidateDelayed(46)
        }
    }
}
