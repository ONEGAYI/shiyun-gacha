package com.suian.shiyungacha

import android.media.MediaPlayer
import android.os.Bundle
import android.util.Log
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback
import androidx.activity.compose.setContent
import java.io.FileNotFoundException
import java.time.ZoneId

/** 家庭版只展示已保存的整桌；独立审片仍保留原来的搭配台和确定性取景入口。 */
class FeastActivity : ComponentActivity() {
    private var backdrop: BoardTexture? = null
    internal var audio: MediaPlayer? = null
        private set
    private lateinit var desk: FeastDesk
    private val prefs by lazy { getSharedPreferences("feast19", MODE_PRIVATE) }
    private val family get() = application as? FamilyApplication
    internal val integrated get() = family != null
    internal val ledger get() = family?.ledger
    internal val table by lazy { family?.table }
    private val rules by lazy { table?.rules ?: TableRules() }

    @Suppress("DEPRECATION")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prepareDeskWindow(integrated)
        window.setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE)
        if (integrated && intent.getBooleanExtra(FamilyApplication.JOURNAL, false)) {
            // 从首页看食记不依赖菜单或场景是否可用。
            setContent {
                val history = readFamilyData(this@FeastActivity, "待选餐或食记", ::journal) ?: return@setContent
                JournalCalendar(history, onBack = { finish() }, ledger = ledger)
            }
            return
        }

        val order = table
        if (integrated && order == null) {
            // 进程已重启，待选仍在本机；首页负责按菜单恢复，不能在这里重抽。
            finish()
            return
        }
        val state = order?.state ?: FeastSession.forScreening(java.io.File(cacheDir, "feast.seed")).also {
            it.restore(prefs.getString("pending", null))
        }
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)

        val frame = FrameLayout(this)
        if (integrated) frame.fitFamilyDesk()
        val meal = order?.meal ?: Meal.BREAKFAST
        try {
            val lens = if (!integrated && meal == Meal.BREAKFAST) prepareMorning(frame) else null
            val stage = familyScene(integrated, meal, order?.reveal == true)?.prepareOrSimple({ error ->
                Log.w("Feast19", "场景文件缺失，直接上桌", error)
                releaseTrack()
            }) { scene ->
                val track = scene.sound(rules.music, rules.effects)
                audio = track?.let(::prepareTrack)
                audio?.setOnErrorListener { _, what, extra ->
                    Log.e("Feast19", "${scene.version} audio error $what/$extra")
                    releaseTrack()
                    if (::desk.isInitialized) desk.fail()
                    true
                }
                val quality = checkNotNull(family).quality.choose(this, checkNotNull(order).quality)
                FamilyStage(this, scene, quality, track) { error ->
                    frame.post {
                        if (::desk.isInitialized && desk.activeStage?.scene == scene) {
                            if (error is FileNotFoundException) {
                                Log.w("Feast19", "${scene.version} 缺帧，直接上桌", error)
                                desk.simpleShow()
                            } else {
                                Log.e("Feast19", "${scene.version} 空景解码失败", error)
                                desk.fail()
                            }
                        }
                    }
                }
            }
            desk = FeastDesk(this, state, backdrop, lens, rules.effects, stage)
        } catch (failure: Exception) {
            Log.e("Feast19", "场景加载失败", failure)
            Toast.makeText(this, "场景加载失败，请返回重试", Toast.LENGTH_LONG).show()
            finish()
            return
        }
        frame.addView(desk)
        setContentView(frame)
        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() { if (!desk.back()) finish() }
        })
        backdrop?.seek(desk.atRest()) ?: desk.post { desk.prepared() }
    }

    private fun prepareTrack(path: String): MediaPlayer = assets.openFd(path).use { fd ->
        val player = MediaPlayer()
        try {
            player.setDataSource(fd.fileDescriptor, fd.startOffset, fd.length)
            player.prepare()
            player
        } catch (failure: Exception) {
            player.release()
            throw failure
        }
    }

    internal fun releaseTrack() {
        audio?.release()
        audio = null
    }

    private fun prepareMorning(frame: FrameLayout): BasketLens {
        val scene = BoardChoice.MORNING
        val clock = BoardTiming(assets.open(scene.sheet).bufferedReader().use { it.readText() }, scene)
        audio = morningTrack(checkNotNull(scene.sound), rules.music, rules.effects)?.let(::prepareTrack)
        backdrop = BoardTexture(this, clock, null, PrizePlate(0,0) { _, _ -> }, null, null, PathMode.BASE,
            { f -> if (f == desk.atRest()) desk.prepared() }, {}, null,
            { desk.fail() })
        frame.addView(checkNotNull(backdrop).target)
        val rail = assets.open("stage/acting/acting.bin").use { Rail(it.readBytes(),240,471,Rail.ACTING) }
        return BasketLens(clock, rail)
    }

    internal fun saveScreening(confirmed: List<String>? = null) {
        check(!integrated)
        val state = desk.state
        val editor = prefs.edit().putString("pending", state.pack())
        if (!confirmed.isNullOrEmpty()) {
            val names = confirmed.mapIndexed { i, key ->
                state.groups[state.groupAt(i)].label + " · " + state.byId.getValue(key).title
            }
            editor.putString("meal:" + System.currentTimeMillis(), names.joinToString("\n", prefix = "\n"))
        }
        editor.apply()
    }

    internal fun journal() = ledger?.let { JournalIndex(it.history()) }
        ?: JournalIndex(prefs.all, false, ZoneId.systemDefault())

    override fun onPause() {
        backdrop?.stopRecording("cancel")
        if (::desk.isInitialized) desk.pause()
        super.onPause()
    }

    override fun onResume() {
        super.onResume()
        if (::desk.isInitialized) desk.resume()
    }

    override fun onDestroy() {
        if (::desk.isInitialized) desk.release()
        backdrop?.release()
        releaseTrack()
        super.onDestroy()
    }
}
