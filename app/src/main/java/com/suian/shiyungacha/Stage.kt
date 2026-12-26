package com.suian.shiyungacha

import android.content.res.AssetManager
import android.view.Surface
import com.google.android.filament.Engine
import com.google.android.filament.Filament
import com.google.android.filament.SwapChain

/** 渲染器和窗口在三餐、演出、揭晓、重抽之间一直存活；只换绘制的场景。 */
internal class Stage private constructor(private val gpu: Gpu,private val show:BreakfastShow,
                                         private val dish:DishReveal?) {
    private val board=show.board
    companion object {
        fun create(assets: AssetManager,show:BreakfastShow=BreakfastShow.FAMILY,
                   dish:DishReveal?=DishReveal.TEA_EGG): Stage {
            Filament.init()
            val engine = Engine.create(Engine.Backend.OPENGL)
            return try {
                Stage(Gpu(assets,engine),show,dish)
            } catch(e: Throwable) {
                engine.destroy()
                throw e
            }
        }
    }
    private val market = Market(gpu,board)
    private var story: Breakfast? = null
    private val steam = ResultSteam()
    private var width = 1
    private var height = 1
    private var streetWidth = 1
    private var streetHeight = 1
    private var startedAt = 0L

    // 只在首页停稳时逐件上传；第一次滑动不会与所有模型加载、四次栅栏等待挤在同一拍。
    private val warmProps = listOf("lane","acting/shell","acting/plate","acting/egg","acting/token","acting/lid")
    private val warmShots = floatArrayOf(48f,185f,303f,425f)
    private var progress = 0
    private var probe: SwapChain? = null

    fun warmNext(): Boolean {
        if (progress < warmProps.size) {
            gpu.model(warmProps[progress++])
            return false
        }
        val film = story ?: Breakfast(gpu,show,dish).also { story=it }
        val i=progress-warmProps.size
        if (i>=warmShots.size) return true
        val small=probe ?: gpu.engine.createSwapChain(90,200,0L).also { probe=it }
        film.resize(90,200)
        val n=warmShots[i]
        film.prepare(n,n/60f,.5f,true)
        if (paint(small,System.nanoTime()) { film.present() }) progress++
        if (progress < warmProps.size + warmShots.size) return false
        prepareFilm()
        return true
    }

    fun prepareFilm() {
        probe?.let { gpu.engine.destroySwapChain(it) }
        probe=null
        val film=story ?: Breakfast(gpu,show,dish).also { story=it }
        film.resize(width,height)
        progress=warmProps.size+warmShots.size
    }

    fun attachStreet(surface: Surface,w:Int,h:Int): SwapChain {
        streetWidth=w; streetHeight=h
        return gpu.engine.createSwapChain(surface)
    }

    fun attach(surface: Surface, budget: Budget): SwapChain {
        width=budget.w; height=budget.h
        story?.resize(width,height)
        return gpu.engine.createSwapChain(surface)
    }

    // Filament 在 beginFrame 时提交脏材质，必须先更新姿态、遮挡与采样器，再开始提交。
    private inline fun paint(chain: SwapChain,vsync: Long,draw: () -> Unit): Boolean {
        if (!gpu.renderer.beginFrame(chain,vsync)) return false
        try { draw() } finally { gpu.renderer.endFrame() }
        return true
    }

    fun lobby(chain:SwapChain,vsync:Long,frame:MarketFrame,detail:Float):Boolean {
        if(startedAt==0L) startedAt=vsync
        market.resize(streetWidth,streetHeight)
        market.prepare(frame,(vsync-startedAt)/1e9f,detail,vsync)
        return paint(chain,vsync) { market.present() }
    }

    fun render(chain:SwapChain,vsync:Long,n:Float,seconds:Float,detail:Float,
               isEgg:Boolean,street:MarketFrame,previousEgg:Boolean?):Boolean {
        val film=checkNotNull(story)
        // 不取屏幕截图。第一镜复用仍活着的桌面；再抽沿用眼前的菜，雾合拢才换景。
        when(FirstLight.source(n,previousEgg)) {
            FirstLight.Source.MARKET -> {
                if (startedAt==0L) startedAt=vsync
                market.resize(width,height)
                market.prepare(street,if(board) seconds else (vsync-startedAt)/1e9f,detail,vsync,n)
                return paint(chain,vsync) { market.present() }
            }
            FirstLight.Source.RESULT -> film.prepare(Take.LAST.toFloat(),steam.seconds(vsync),
                detail,checkNotNull(previousEgg),n)
            FirstLight.Source.FILM -> film.prepare(n,seconds,detail,isEgg,
                if(show!=BreakfastShow.MORNING && n<FirstLight.CLEAR) n else -1f)
        }
        return paint(chain,vsync) { film.present() }
    }

    fun result(chain:SwapChain,vsync:Long,detail:Float,draw:Draw):Boolean {
        val film=checkNotNull(story)
        film.prepare(Take.LAST.toFloat(),steam.reveal(draw.id,vsync),detail,draw.dish=="茶叶蛋")
        return paint(chain,vsync) { film.present() }
    }

    fun witnessFrame(frame:Int) = checkNotNull(story).witnessFrame(frame)

    fun awaitFirstPicture() = gpu.engine.flushAndWait()

    fun detach(chain:SwapChain) {
        gpu.engine.destroySwapChain(chain)
        gpu.engine.flushAndWait()
    }

    fun close() {
        probe?.let { gpu.engine.destroySwapChain(it) }
        gpu.close()
    }
}
