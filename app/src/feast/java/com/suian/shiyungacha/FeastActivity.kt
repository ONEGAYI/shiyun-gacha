package com.suian.shiyungacha

import android.media.MediaPlayer
import android.os.Bundle
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback

/** 家庭版从当前奖池直接入席；独立审片仍保留原来的搭配台和确定性取景入口。 */
class FeastActivity : ComponentActivity() {
    private var backdrop: BoardTexture? = null
    private var audio: MediaPlayer? = null
    private lateinit var desk: FeastDesk
    private val prefs by lazy { getSharedPreferences("feast19", MODE_PRIVATE) }
    private val family get() = application as? FamilyApplication
    private val page by lazy { intent.getIntExtra(FamilyApplication.PAGE, 0) }
    internal val integrated get() = family != null
    internal val showJournal get() = integrated && intent.getBooleanExtra(FamilyApplication.JOURNAL, false)
    private var pool: Pool? = null
    private lateinit var state: FeastSession
    private var resumeSound = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = 5894
        val app = family
        if (app == null) {
            state = FeastSession.forScreening(java.io.File(cacheDir, "feast.seed"))
            state.restore(prefs.getString("pending", null))
        } else {
            val order = app.order(app.book(page))
            pool = order.first
            state = order.second
        }

        val frame = FrameLayout(this)
        val morning = !showJournal && (pool?.meal ?: Meal.BREAKFAST) == Meal.BREAKFAST
        val lens = if (morning) prepareMorning(frame) else null
        desk = FeastDesk(this, state, backdrop, audio, lens)
        frame.addView(desk)
        setContentView(frame)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (!desk.back()) finish() }
        })
        backdrop?.seek(desk.atRest()) ?: desk.post { desk.prepared() }
    }

    private fun prepareMorning(frame: FrameLayout): BasketLens {
        val scene = BoardChoice.MORNING
        val clock = BoardTiming(assets.open(scene.sheet).bufferedReader().use { it.readText() }, scene)
        audio = assets.openFd(checkNotNull(scene.sound)).use { fd ->
            MediaPlayer().apply {
                setDataSource(fd.fileDescriptor, fd.startOffset, fd.length)
                prepare()
            }
        }
        val profile = family?.let { app ->
            val display = resources.displayMetrics
            val quality = app.quality.choose(this, app.book(page).quality)
            FamilyFilm(applicationContext, app.quality, quality,
                dimensions(display.widthPixels, display.heightPixels, quality))
        }
        backdrop = BoardTexture(this, clock, null, PrizePlate(0,0) { _, _ -> }, null, null, PathMode.BASE,
            { f -> if (f == desk.atRest()) desk.prepared() }, {}, profile,
            { desk.fail() })
        frame.addView(checkNotNull(backdrop).target)
        val rail = assets.open("stage/acting/acting.bin").use { Rail(it.readBytes(),240,471,Rail.ACTING) }
        return BasketLens(clock, rail)
    }

    fun saveMeal(confirmed: List<String>? = null) {
        val editor = prefs.edit()
        val current = pool
        if (current == null) editor.putString("pending", state.pack())
        else {
            val key = FamilyMeals.slot(page)
            if (state.wall.isEmpty()) editor.remove(key)
            else editor.putString(key, FamilyMeals.pending(current, state))
        }
        if (!confirmed.isNullOrEmpty()) {
            val names = confirmed.mapIndexed { i, key ->
                state.groups[state.groupAt(i)].label + " · " + state.byId.getValue(key).title
            }
            // 新日志用换行分隔，菜名中的顿号属于名称。待选餐和食记同时落在一次编辑里。
            val lines = if (current == null) names else listOf(current.name) + names
            editor.putString("meal:" + System.currentTimeMillis(), lines.joinToString("\n", prefix = "\n"))
            if (integrated) Toast.makeText(this, "这餐已记入食记", Toast.LENGTH_SHORT).show()
        }
        editor.apply()
    }

    fun journal(): List<Pair<Long, String>> = prefs.all.mapNotNull { (k, v) ->
        if (k.startsWith("meal:")) k.substringAfter(':').toLong() to (v as String) else null
    }.sortedByDescending { it.first }

    override fun onPause() {
        backdrop?.stopRecording("cancel")
        desk.pause()
        resumeSound = audio?.isPlaying == true
        if (resumeSound) audio?.pause()
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        desk.resume()
        if (resumeSound && !desk.sceneFault) audio?.start()
        resumeSound = false
    }

    override fun onDestroy() {
        desk.release()
        backdrop?.release()
        audio?.release()
        super.onDestroy()
    }
}
