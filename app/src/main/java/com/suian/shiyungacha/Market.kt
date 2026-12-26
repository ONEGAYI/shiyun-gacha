package com.suian.shiyungacha

import android.opengl.Matrix
import com.google.android.filament.*
import kotlin.math.*
import com.suian.shiyungacha.Portico.Companion.Y
import com.suian.shiyungacha.Portico.Companion.Z
import com.suian.shiyungacha.Portico.Companion.AIM

/** 一维轨道、两组可见摊位、一根过镜的柱。没有按来源/目的地分支的切换脚本。 */
internal class Market(private val gpu: Gpu,private val board:Boolean=false) {
    private val stalls = Storefront.read(gpu.bytes("stage/market/stalls.json").decodeToString())
    private val hall = gpu.scene()
    private val reflected = gpu.scene()
    private val view = gpu.view(hall)
    private val mirrorView = gpu.view(reflected)
    private val water = gpu.instance("canal")
    private val atmosphere = gpu.instance("breath")
    private val trim = gpu.instance("passage")
    private val pillar: Node
    private val lamp: Node
    private val layers = HashMap<String,Texture>()

    private var lens = Portico(.45f)
    private val aspect get() = lens.aspect
    private var zoom = 1f
    private var sinPitch = Portico.sinPitch
    private var cosPitch = Portico.cosPitch
    private var lift = 0f
    private val fx get() = lens.fx*zoom
    private val fy get() = lens.fy*zoom
    private var targetWidth=0
    private var targetHeight=0
    private val filter = RailFilter()
    private val transform = FloatArray(16)
    private var lastPosition: Float? = null
    private var previousTime = 0f
    private var velocity = 0f
    private var swing = 0f
    private var angularSpeed = 0f
    private var currentA: Stall? = null
    private var currentB: Stall? = null

    private inner class Stall(val spec: Storefront) {
        private val cast = arrayOf(gpu.model(spec.hero),gpu.model(spec.sides))
        val horizon = layers.getOrPut(spec.horizon) {
            gpu.paint(gpu.bytes("stage/market/${spec.horizon}.webp"))
        }
        private val finishes = cast.map { prop ->
            gpu.instance("vessel").apply {
                setParameter("atlas",prop.color,gpu.mipClamp)
                setParameter("board",if(board) 1f else 0f)
                color("light",spec.keyLight)
                color("amber",spec.accent)
            }
        }
        private val nodes = cast.mapIndexed { i, prop ->
            gpu.node(hall,prop.mesh,finishes[i],3,false)
        }
        private val reflections = cast.mapIndexed { i, prop ->
            gpu.node(reflected,prop.mesh,finishes[i],3,false)
        }

        fun show(active: Boolean) {
            for (i in nodes.indices) {
                nodes[i].show(active)
                reflections[i].show(active)
            }
        }

        fun place(tag: String, rail: Arcade, index: Int, seconds: Float) {
            val dx = rail.x(index)
            val dz = rail.recess(index)
            val px = dx + spec.offset
            val turn = rail.yaw(index)
            val v = spec.plume
            val plumeZ = dz + spec.steamDepth
            val drift = .045f * sin(seconds*1.42f + index*3.42f)
            val dist = depth(v[1]*spec.scale,plumeZ)
            atmosphere.setParameter("plume$tag",sx(px+v[0]+drift,dist),sy(v[1]*spec.scale,plumeZ,dist),
                fx*.78f/dist,v[2])
            water.setParameter("station$tag",px,dz,spec.scale*spec.baseRadius,index-rail.position)
            val shadow = spec.sideShadow
            val phi = Math.toRadians((turn*.39).toDouble())
            water.setParameter("shadow$tag",dx+(cos(phi)*shadow[0]+sin(phi)*shadow[1]).toFloat(),
                dz+(cos(phi)*shadow[1]-sin(phi)*shadow[0]).toFloat(),shadow[2])
            for (i in nodes.indices) {
                val x = if (i == 0) px else dx
                val scale = if (i == 0) spec.scale else 1f
                val yaw = if (i == 0) spec.yaw+turn else turn*.39f
                Matrix.setIdentityM(transform,0)
                Matrix.translateM(transform,0,x,0f,dz)
                Matrix.rotateM(transform,0,yaw,0f,1f,0f)
                Matrix.scaleM(transform,0,scale,scale,scale)
                nodes[i].move(transform)
                transform[5] = -scale
                reflections[i].move(transform)
                finishes[i].opening(rail.postX)
                finishes[i].setParameter("side",if(tag=="A") -1f else 1f)
                finishes[i].setParameter("pulse",sin(seconds*1.3f+index))
                finishes[i].setParameter("lift",if(i==0 && spec.hero=="assets") lift else 0f)
            }
        }
    }

    private val main = stalls.mapValues { Stall(it.value) }
    private val twins = mutableMapOf<String,Stall>()

    init {
        val props = Pavilion(gpu)
        pillar = gpu.node(hall,props.pillar(),trim,5)
        lamp = gpu.node(hall,props.lantern(),trim,6)
        val initial = main.values.first()
        bind(initial, initial)
        gpu.node(hall,gpu.screen,water,0)
        gpu.node(hall,gpu.screen,atmosphere,7)
        gpu.node(reflected,gpu.screen,gpu.instance("black"),0)
        val mirror = gpu.reflection(mirrorView,270,600)
        water.setParameter("mirror",mirror,gpu.linear)
        atmosphere.setParameter("board",if(board) 1f else 0f)
        water.setParameter("eye",Y,Z,Arcade.POST_DEPTH,if(board) 1f else 0f)
        for (mat in arrayOf(water,atmosphere,trim)) mat.setParameter("grain",gpu.grain,gpu.tiled)
    }

    private fun depth(y: Float,z: Float) = cosPitch*(Z-z)+sinPitch*(Y-y)
    private fun sx(x: Float,d: Float) = .5f+fx*x/d
    private fun sy(y: Float,z: Float,d: Float) = .5f+fy*((y-Y)*cosPitch+(Z-z)*sinPitch)/d
    private fun MaterialInstance.color(id: String,c: FloatArray) = setParameter(id,c[0],c[1],c[2])

    private fun MaterialInstance.opening(postX: Float) {
        setParameter("portal",Portico.STANDOFF/fx,cosPitch,sinPitch/fy,postX)
    }

    fun resize(width: Int,height: Int) {
        if(width==targetWidth && height==targetHeight) return
        targetWidth=width; targetHeight=height
        lens = Portico(width.toFloat()/height)
        view.viewport=Viewport(0,0,width,height)
    }

    private fun bind(a: Stall,b: Stall) {
        if (currentA === a && currentB === b) return
        currentA?.show(false)
        currentB?.show(false)
        currentA = a
        currentB = b
        water.setParameter("leftBank",a.horizon,gpu.mipClamp)
        water.setParameter("rightBank",b.horizon,gpu.mipClamp)
        water.color("pigmentA",a.spec.pigment)
        water.color("pigmentB",b.spec.pigment)
        water.color("sunA",a.spec.accent)
        water.color("sunB",b.spec.accent)
    }

    fun prepare(frame: MarketFrame, seconds: Float, detail: Float, vsync:Long, launch:Float=-1f) {
        val position=filter.sample(frame.position,vsync)
        val track = Arcade.sample(position, frame.pools.size)
        val first = frame.pools[track.left].name
        val second = frame.pools[track.right].name
        val a = main.getValue(first)
        val b = if (first != second) main.getValue(second) else
            twins.getOrPut(second) { Stall(stalls.getValue(second)) }
        bind(a,b)
        val dt = (seconds-previousTime).coerceIn(.004f,.045f)
        val rate = (position-(lastPosition ?: position))/dt
        previousTime = seconds
        lastPosition = position
        velocity += (rate.coerceIn(-5f,5f)-velocity)*(1f-exp(-dt*17f))
        // 挂灯相对木柱有惯性，柱子本身永远钉在分界线上。
        angularSpeed += (18f*velocity-53f*swing-8.7f*angularSpeed)*dt
        swing = (swing+angularSpeed*dt).coerceIn(-.64f,.64f)
        val moving = min(1f,abs(velocity)*.39f)
        val tilt = swing*14f + 1.25f*sin(seconds*1.65f)
        // 移镜时桌面反射、檐柱裁剪和蒸汽跟着同一台相机，回到首页恢复原投影。
        zoom=FirstLight.zoom(launch)
        lift=FirstLight.lift(launch)
        val aim=if(board) FirstLight.aim(launch) else AIM+.42f*smooth(8f,24f,launch)
        val distance=sqrt((Y-aim)*(Y-aim)+Z*Z)
        sinPitch=(Y-aim)/distance
        cosPitch=Z/distance
        water.setParameter("lens",fx,fy,cosPitch,sinPitch)
        atmosphere.setParameter("launch",launch,FirstLight.cover(launch),
            FirstLight.x(launch),FirstLight.y(launch))
        gpu.camera.setProjection(Math.toDegrees(2.0*atan(.5/fy)),aspect.toDouble(),.03,44.0,Camera.Fov.VERTICAL)
        gpu.camera.lookAt(0.0,Y.toDouble(),Z.toDouble(),0.0,aim.toDouble(),0.0,0.0,1.0,0.0)
        val timing = seconds%2048f
        water.opening(track.postX)
        atmosphere.opening(track.postX)
        water.setParameter("pace",track.postX,timing,moving,-position*Arcade.PITCH)
        atmosphere.setParameter("time",timing,aspect,detail,-track.postX)
        a.place("A",track,track.left,timing)
        b.place("B",track,track.right,timing)
        a.show(lens.drawLeft(track.postX))
        b.show(track.right!=track.left && lens.drawRight(track.postX))
        if (track.right==track.left) atmosphere.setParameter("plumeB",0f,0f,0f,0f)
        trim.setParameter("time",timing)
        val x = track.postX
        val z = Arcade.POST_DEPTH
        val lx = x-.40f
        val ly = 2.31f
        val visible = abs(x)<1.91f && track.right!=track.left
        pillar.show(visible)
        lamp.show(visible)
        Matrix.setIdentityM(transform,0)
        Matrix.translateM(transform,0,x,0f,z)
        pillar.move(transform)
        Matrix.setIdentityM(transform,0)
        Matrix.translateM(transform,0,lx,ly,z+.034f)
        Matrix.rotateM(transform,0,tilt,0f,0f,1f)
        lamp.move(transform)
        val d = depth(ly-.49f,z+.034f)
        atmosphere.setParameter("lamp",sx(lx+.49f*sin(tilt*.0174533f),d),sy(ly-.49f,z+.034f,d),
            if (visible) 1f else 0f,0f)
        submittedPosition = position
    }

    private var submittedPosition = 0f

    fun present() {
        gpu.renderer.render(mirrorView)
        gpu.renderer.render(view)
        traceRail("Shiyun.Rail",(submittedPosition*10000).toLong())
    }

}
