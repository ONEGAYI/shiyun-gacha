package com.suian.shiyungacha

import com.google.android.filament.*
import kotlin.math.*

/** 共用一台透视摄影机。实景先写颜色和深度，再积分镜头光圈、快门、云和镜前的演员。 */
internal class Breakfast(private val gpu: Gpu,show:BreakfastShow,dish:DishReveal?) {
    // 食签墙按格子端出整盘；场景仍负责筷子挑盖、撞镜、烟雾和摄影。
    private val wall=dish==null
    private val board=show.board
    private val morning=show==BreakfastShow.MORNING
    private val travel = if(board) gpu.bytes("animatic/board.bin") else null
    private val film = FilmSample(travel,show) { gpu.bytes("stage/$it") }
    private val matrix = FloatArray(16)
    private val peak = FloatArray(3)
    private val center = FloatArray(3)
    private val scene = gpu.scene()
    private val geometry = gpu.view(scene)
    private val downScene = gpu.scene()
    private val reduction = gpu.view(downScene)
    private val screenScene = gpu.scene()
    private val screen = gpu.view(screenScene)
    private val droplets = MistDrops(gpu,screenScene)
    private val sky = gpu.instance("world")
    private val lake = gpu.instance("water")
    private val optics = gpu.instance(if(!morning) "flare" else "banquet")
    private val meal=if (dish==null || dish==DishReveal.TEA_EGG) null else SpecialDish(gpu,scene,dish)
    private val sticks=if (morning) Lacquer() else null
    private val rodNames=Array(sticks?.rows?.size ?: 0) { "rod$it" }
    private val down = gpu.instance("aperture")
    private val glass = gpu.instance("mist")
    private val cover: Node
    private val table: Node
    private val paints = ArrayList<MaterialInstance>()
    private val vapour = ArrayList<Pair<MaterialInstance,Node>>()
    private var full:Plate? = null
    private var small:Plate? = null
    private var width=0
    private var height=0
    private var aspect=.45f
    private var ground=false

    private fun actor(id: String, code: Int): Node {
        val prop = gpu.model(id)
        val material = gpu.instance("models").apply {
            setParameter("atlas",prop.color,if (code==1) gpu.linear else gpu.mipClamp)
            setParameter("grain",gpu.grain,gpu.tiled)
            setParameter("scenery",code.toFloat())
        }
        paints.add(material)
        return gpu.node(scene,prop.mesh,material,if(code==1)2 else 3,false)
    }

    private val city = actor("lane",1)
    private val actors = listOf("shell","lid","plate","egg","token").mapIndexed { i,s ->
        actor("acting/$s",i+2)
    }

    init {
        for(mat in listOf(sky,lake,optics,glass)) mat.setParameter("grain",gpu.grain,gpu.tiled)
        // 0：正式试演，1：流星分镜，2：晨光，所有早餐共享。
        val mode=when(show) {
            BreakfastShow.FAMILY -> 0f
            BreakfastShow.METEOR -> 1f
            BreakfastShow.MORNING -> 2f
        }
        for (mat in listOf(optics,sky,lake,glass)+paints) mat.setParameter("board",mode)
        for (mat in paints) mat.setParameter("serving",0f,0f)
        if (morning) {
            optics.setParameter("witnessFrame",0f)
            optics.setParameter("hand",gpu.paint(gpu.bytes("triptych/hand.png")),gpu.mipClamp)
        }
        optics.setParameter("cloud",gpu.field("cloud",1536,1344),gpu.linear)
        optics.setParameter("bankField",gpu.field("bankField",1536,896),gpu.linear)
        gpu.node(scene,gpu.screen,sky,0)
        val floor=gpu.shape(floatArrayOf(-160f,0f,3.67f,160f,0f,3.67f,160f,0f,-195f,-160f,0f,-195f),
            shortArrayOf(0,1,2,0,2,3))
        table=gpu.node(scene,floor,lake,1)
        for ((i,z) in floatArrayOf(-.74f,-.28f,.51f,.76f).withIndex()) {
            val material=gpu.instance("kettle").apply {
                setParameter("grain",gpu.grain,gpu.tiled)
                setParameter("board",mode)
                setParameter("row",i.toFloat())
            }
            val plane=gpu.shape(floatArrayOf(-1.73f,.81f,z,1.73f,.81f,z,1.73f,3.63f,z,-1.73f,3.63f,z),
                shortArrayOf(0,1,2,0,2,3))
            vapour.add(material to gpu.node(scene,plane,material,4+i/2,false))
        }
        gpu.node(downScene,gpu.screen,down,0)
        gpu.node(screenScene,gpu.screen,optics,0)
        cover=gpu.node(screenScene,gpu.screen,glass,7,false)
    }

    fun resize(w:Int,h:Int) {
        if(w<2 || h<2 || (width==w && height==h)) return
        width=w; height=h
        aspect=w.toFloat()/h
        screen.viewport=Viewport(0,0,w,h)
        val filmPlane=gpu.negative(geometry,w,h)
        val negative=gpu.reduced(reduction,max(1,(w+3)/4),max(1,(h+3)/4))
        for (m in listOf(down,optics)) {
            m.setParameter("plate",filmPlane.color,gpu.linear)
        }
        optics.setParameter("zMap",checkNotNull(filmPlane.depth),gpu.nearest)
        down.setParameter("pixel",1f/w,1f/h)
        optics.setParameter("bokeh",negative.color,gpu.linear)
        full?.let { gpu.retire(it) }
        small?.let { gpu.retire(it) }
        full=filmPlane
        small=negative
    }

    private fun camera(p: FloatArray) {
        val x=p[0].toDouble(); val y=p[1].toDouble(); val z=p[2].toDouble()
        gpu.camera.setProjection(Math.toDegrees(2.0*atan(800.0/p[12])),aspect.toDouble(),
            .025,276.0,Camera.Fov.VERTICAL)
        gpu.camera.lookAt(x,y,z,x-p[9],y-p[10],z-p[11],p[6].toDouble(),p[7].toDouble(),p[8].toDouble())
    }

    private fun MaterialInstance.vector(key:String,a:FloatArray) = setParameter(key,a[0],a[1],a[2],a[3])

    private fun light(p:FloatArray) {
        if (!morning) {
            optics.setParameter("star",p[16],p[17],p[18],p[19])
            optics.setParameter("streak",p[20],p[21],p[25],p[28])
            // 分镜里提梁要先于镜头镀膜被读到，只留很浅的弧光色散。
            optics.setParameter("optics",p[24],if(board) p[26]*.18f else p[26],p[27],0f)
            optics.setParameter("birth",p[22],p[23],p[29],p[30])
            optics.vector("shutterStar",film.shutterStar)
        }
        optics.setParameter("airEye",p[32],p[33],p[34],p[12])
        optics.setParameter("airStar",p[35],p[36],p[37],p[38])
        optics.setParameter("airRight",p[3],p[4],p[5])
        optics.setParameter("airUp",p[6],p[7],p[8])
        optics.setParameter("airFront",-p[9],-p[10],-p[11])
    }

    private fun focus(p:FloatArray) {
        // Filament 的反向深度存的是 near / z。镜头表中的弥散圆是直径，不是半径。
        val lens=film.lens
        optics.setParameter("lens",p[12],lens[0],lens[1]*.5f,40f)
        optics.vector("viewX",film.viewMotion.rows[0])
        optics.vector("viewY",film.viewMotion.rows[1])
        optics.vector("viewZ",film.viewMotion.rows[2])
        optics.vector("moveX",film.objectMotion.rows[0])
        optics.vector("moveY",film.objectMotion.rows[1])
        optics.vector("moveZ",film.objectMotion.rows[2])
        optics.vector("actor",film.actor)
        optics.vector("cap",film.plane)
    }

    private fun performance(n:Float,seconds:Float,detail:Float,isEgg:Boolean) {
        val p=film.pose
        for (i in actors.indices) {
            val on=when(i) {
                0 -> true
                1 -> if(board) LidAct.visible(n) else n<375f
                2 -> !wall && n>=378f
                3 -> !wall && n>=378f && isEgg && meal==null
                else -> !wall && n>=378f && !isEgg
            }
            if(on) {
                val off=13+i*16
                p.copyInto(matrix,0,off,off+16)
                actors[i].move(matrix)
            }
            actors[i].show(on)
        }
        meal?.at(n,p)
        if(n>=240f && n<280f) {
            Sensor.project(p,1,-.00661126f,1.2054789f,.00220816f,peak)
            Sensor.project(p,if(isEgg)3 else 4,0f,0f,0f,center)
            glass.setParameter("orb",(center[0]-360f)/720f,(center[1]-800f)/720f,
                (peak[0]-360f)/720f,(peak[1]-800f)/720f)
            glass.setParameter("strikeScale",p[12]/max(.025f,peak[2])/720f)
            glass.setParameter("clock",n,aspect/.45f,seconds,detail)
        }
    }

    fun prepare(n:Float,seconds:Float,detail:Float,egg:Boolean,launch:Float=-1f) {
        film.at(n,egg,hero=true,aspect=aspect)
        val p=film.pose
        val track=film.track
        val scale=aspect/.45f
        val travel=track[31]
        camera(p)
        optics.setParameter("clock",n,scale,travel,detail)
        optics.setParameter("eye",p[0],p[1],p[2])
        if(n<250f) light(track)
        if(morning && n>241f && n<275f) {
            // 笼口的热雾以真实摄影机和锅底为界，不继承天上云场的缩放。
            optics.setParameter("airRight",p[3],p[4],p[5])
            optics.setParameter("airUp",p[6],p[7],p[8])
            optics.setParameter("airFront",-p[9],-p[10],-p[11])
        }
        if (sticks!=null) {
            sticks.at(if(wall && n>=378f) 0f else n,p,track)
            for (i in sticks.rows.indices) optics.vector(rodNames[i],sticks.rows[i])
        } else {
            val inSky=launch>=FirstLight.JOIN
            optics.setParameter("launch",launch,FirstLight.cover(launch),
                if(inSky) track[16]-360f else FirstLight.x(launch),
                if(inSky) 800f-track[17] else FirstLight.y(launch))
        }
        droplets.sample(n,scale,film)
        cover.show(n>=240f && n<280f)
        ground=n>=87f
        if(!ground) return
        focus(p)
        sky.setParameter("clock",n,scale,travel,detail)
        lake.setParameter("clock",n,scale,travel,detail)
        lake.setParameter("eye",p[0],p[1],p[2])
        lake.setParameter("spark",track[13],track[14],track[15])
        city.show(n>=165f)
        performance(n,seconds,detail,egg)
        for ((mat,node) in vapour) {
            node.show(n>=249f)
            if(n>=249f) mat.setParameter("clock",n,seconds,scale,detail)
        }
        val subject=if(egg) 61 else 77
        for (mat in paints) {
            if (meal!=null && n>=378f) mat.setParameter("dishPose",p[57],meal.lift,p[59],meal.plateShadow)
            else if(!wall && n>=378f) mat.setParameter("dishPose",p[subject+12],p[subject+13],p[subject+14],
                if(egg) 1f else -1f)
            else mat.setParameter("dishPose",0f,0f,0f,0f)
            if (morning) mat.setParameter("serving",if(wall) 10f else p[57],p[59])
            mat.setParameter("clock",n,scale,travel,detail)
            mat.setParameter("eye",p[0],p[1],p[2])
            mat.setParameter("meteor",track[13],track[14],track[15])
        }
    }

    fun witnessFrame(frame:Int) {
        check(morning)
        optics.setParameter("witnessFrame",frame+1f)
    }

    fun present() {
        if(ground) {
            gpu.renderer.render(geometry)
            gpu.renderer.render(reduction)
        }
        gpu.renderer.render(screen)
    }
}
