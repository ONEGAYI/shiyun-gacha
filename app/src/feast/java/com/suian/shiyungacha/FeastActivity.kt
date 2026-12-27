package com.suian.shiyungacha

import android.app.Activity
import android.media.MediaPlayer
import android.os.Bundle
import android.view.*
import android.widget.FrameLayout

/** V19：同一扇实时摄影窗口，上层只绘制菜品、动效和可交互食签。 */
class FeastActivity : Activity() {
    private lateinit var backdrop:BoardTexture
    private lateinit var audio:MediaPlayer
    private lateinit var desk:FeastDesk
    private val prefs by lazy { getSharedPreferences("feast19",MODE_PRIVATE) }
    private val state by lazy { FeastSession.forScreening(java.io.File(cacheDir,"feast.seed")) }
    private var resumeSound=false
    private val scene=BoardChoice.MORNING
    override fun onCreate(saved:Bundle?) {
        super.onCreate(saved)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility=5894
        state.restore(prefs.getString("pending",null))
        val clock=BoardTiming(assets.open(scene.sheet).bufferedReader().use{it.readText()},scene)
        audio=assets.openFd(checkNotNull(scene.sound)).use { fd ->
            MediaPlayer().apply {
                setDataSource(fd.fileDescriptor,fd.startOffset,fd.length)
                prepare()
            }
        }
        val windowFrame=FrameLayout(this)
        backdrop=BoardTexture(this,clock,null,PrizePlate(0,0){_,_->},null,null,PathMode.BASE,
            { f -> if(!desk.sceneFault && !desk.ready && f==desk.atRest()) { desk.ready=true; desk.invalidate() } },
            {}, { desk.sceneFault=true; desk.invalidate() })
        windowFrame.addView(backdrop.target)
        val rail=assets.open("stage/acting/acting.bin").use { Rail(it.readBytes(),240,471,Rail.ACTING) }
        desk=FeastDesk(this,state,backdrop,audio,BasketLens(clock,rail))
        windowFrame.addView(desk)
        setContentView(windowFrame)
        backdrop.seek(desk.atRest())
    }
    fun saveMeal(confirmed:List<String>?=null) {
        val e=prefs.edit().putString("pending",state.pack())
        if(!confirmed.isNullOrEmpty()) {
            val stamp=System.currentTimeMillis()
            val names=confirmed.mapIndexed { i,k->state.groups[state.groupAt(i)].label+" · "+state.byId.getValue(k).title }
            e.putString("meal:$stamp",names.joinToString("、"))
        }
        e.apply()
    }
    fun journal():List<Pair<Long,String>> = prefs.all.mapNotNull { (k,v)->
        if(k.startsWith("meal:")) k.substringAfter(':').toLong() to (v as String) else null
    }.sortedByDescending { it.first }
    override fun onPause(){
        desk.pause()
        resumeSound=audio.isPlaying
        if(resumeSound) audio.pause()
        super.onPause()
    }
    override fun onResume(){
        super.onResume()
        desk.resume()
        if(resumeSound) audio.start()
        resumeSound=false
    }
    @Deprecated("prototype back navigation")
    override fun onBackPressed() { if(!desk.back()) finish() }
    override fun onDestroy(){
        desk.release()
        backdrop.release()
        audio.release()
        super.onDestroy()
    }
}
