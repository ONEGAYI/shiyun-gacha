package com.suian.shiyungacha

import kotlin.math.*

/** 以朝上的 y 轴为旋转轴；各圈依次从底向外、向上、再往里收。 */
internal class DishMesh private constructor(
    private val sectors: Int,
    profile: FloatArray,
    deform: (Point,Int,Float) -> Unit = { _,_,_ -> }
) {
    private class Point(var radius: Float, var y: Float, var occlusion: Float = 0f)

    private val rings = profile.size/2
    val xyz = FloatArray(sectors*rings*3)
    val uv = FloatArray(sectors*rings*2)
    val indices = ShortArray(sectors*(rings-1)*6)

    init {
        var face = 0
        for (i in 0 until rings) for (j in 0 until sectors) {
            val a = (2.0*PI*j/sectors).toFloat()
            val p = Point(profile[2*i],profile[2*i+1])
            deform(p,i,a)
            val k = i*sectors+j
            xyz[3*k] = p.radius*cos(a)
            xyz[3*k+1] = p.y
            xyz[3*k+2] = p.radius*sin(a)
            uv[2*k] = (p.occlusion*32f).roundToInt().toFloat()
            if (i == rings-1) continue
            val next = i*sectors+(j+1)%sectors
            indices[face++] = k.toShort()
            indices[face++] = (k+sectors).toShort()
            indices[face++] = next.toShort()
            indices[face++] = next.toShort()
            indices[face++] = (k+sectors).toShort()
            indices[face++] = (next+sectors).toShort()
        }
        // Gpu.shape 只有一对 UV。八面体投影压下法线，U 的整数位留给褶内遮蔽。
        for (i in 0 until rings) for (j in 0 until sectors) {
            val k = i*sectors+j
            val u = 3*min(k+sectors,sectors*rings-sectors+j)
            val d = 3*max(k-sectors,j)
            val l = 3*(i*sectors+(j+sectors-1)%sectors)
            val r = 3*(i*sectors+(j+1)%sectors)
            val dx = xyz[u]-xyz[d]
            val dy = xyz[u+1]-xyz[d+1]
            val dz = xyz[u+2]-xyz[d+2]
            val ax = xyz[r]-xyz[l]
            val ay = xyz[r+1]-xyz[l+1]
            val az = xyz[r+2]-xyz[l+2]
            val x = dy*az-dz*ay
            val y = dz*ax-dx*az
            val z = dx*ay-dy*ax
            val length = abs(x)+abs(y)+abs(z)
            fun project(v:Float,w:Float): Float = when {
                length == 0f -> if(i == 0) 1f else 0f
                y >= 0f -> v/length
                else -> (1f-abs(w)/length)*if(v>=0f) 1f else -1f
            }
            uv[2*k] += .5f+.49f*project(x,z)
            uv[2*k+1] = .5f+.49f*project(z,x)
        }
    }

    companion object {
        data class Center(val x:Float,val z:Float)
        val buns = listOf(Center(-.043f,.209f), Center(-.161f,-.145f), Center(.204f,-.065f))

        // acting/plate.glb 内沿相对盘心的剖面，单位与演出矩阵一致。
        private val plateProfile = floatArrayOf(0f,0f, .144f,0f, .204f,.002f, .254f,.006f,
            .300f,.013f, .358f,.027f, .404f,.044f, .436f,.058f, .45f,.066f)

        fun plate(r:Float): Float {
            for (i in 2 until plateProfile.size step 2) {
                val hi = plateProfile[i]
                if (r <= hi) {
                    val lo = plateProfile[i-2]
                    val base = plateProfile[i-1]
                    return base+(r-lo)/(hi-lo)*(plateProfile[i+1]-base)
                }
            }
            return plateProfile.last()
        }

        fun shadow() = DishMesh(128,FloatArray(plateProfile.size) { i ->
            plateProfile[plateProfile.size-2-2*(i/2)+i%2]
        })

        fun bun(index:Int): DishMesh {
            val center = buns[index]
            val pleats = 15-index
            val profile = floatArrayOf(
                0f,0f, .045f,0f, .085f,0f, .106f,0f, .12f,.003f, .134f,.01f,
                .148f,.024f, .161f,.044f, .169f,.069f, .173f,.092f, .173f,.116f,
                .170f,.137f, .164f,.157f, .156f,.176f, .145f,.193f, .131f,.209f,
                .115f,.222f, .099f,.233f, .082f,.242f, .069f,.25f, .058f,.257f,
                .051f,.264f, .044f,.268f, .037f,.268f, .031f,.265f, .025f,.258f,
                .020f,.247f, .017f,.237f, .012f,.23f, .006f,.227f, 0f,.226f)
            return DishMesh(pleats*12,profile) { p,i,a ->
                // 从包肚慢慢拧向收口。主褶一侧滚圆，另一侧陡折，捏口处有深窝。
                val r = p.radius
                val h = p.y
                val angle = a+index*1.7f
                val turn = ((i-9)/14f).coerceIn(0f,1f)
                val twist = (.28f+.045f*index)*turn*turn
                val phase = pleats*(angle+twist)+.91f*sin(3f*angle)+.73f*cos(5f*angle+turn)
                val fold = .5f+.5f*cos(phase+.45f*sin(phase+1.4f))
                val valley = fold*fold*fold
                val reach = ((turn-.18f+.09f*sin(6f*angle))*1.72f).coerceIn(0f,1f)
                val amount = reach*reach*(3f-2f*reach)*min(1f,r/.036f)
                val pinch = amount*(.89f+.19f*cos(7f*angle))*(.005f-.022f*valley)
                val bulge = .013f*sin(3f*angle+turn)+.009f*cos(5f*angle)+.005f*sin(8f*angle)
                p.radius = r*(1f+bulge)+pinch*cos(1.47f*turn)
                val floor = plate(hypot(center.x+p.radius*cos(a),center.z+p.radius*sin(a)))
                val crown = amount*(.005f*sin(4f*angle+turn)+.003f*cos(7f*angle)-.006f*turn)
                p.y = h*(1f-.027f*index)+pinch*sin(1.47f*turn)+crown+
                    floor*(1f-h/.095f).coerceAtLeast(0f)
                p.occlusion = .57f*valley*amount+((i-23)/7f).coerceIn(0f,1f)
            }
        }

        fun bowl() = DishMesh(128,floatArrayOf(
            0f,.873f, .115f,.873f, .128f,.870f, .132f,.862f, .136f,.860f,
            .15f,.86f, .154f,.863f, .157f,.876f, .164f,.883f, .181f,.888f,
            .225f,.899f, .266f,.914f, .301f,.933f, .332f,.957f, .358f,.986f,
            .379f,1.019f, .397f,1.058f, .409f,1.099f, .416f,1.132f,
            .420f,1.144f, .421f,1.15f, .419f,1.155f, .415f,1.158f,
            .410f,1.158f, .405f,1.155f, .403f,1.15f, .401f,1.134f,
            .393f,1.104f, .38f,1.063f, .357f,1.016f, .332f,.985f,
            .301f,.96f, .258f,.936f, .20f,.92f, .14f,.915f, 0f,.915f))

        fun egg() = DishMesh(112,floatArrayOf(
            .396f,1.111f, .393f,1.109f, .39f,1.106f, .384f,1.105f,
            .377f,1.105f, .36f,1.105f, 0f,1.105f))

        fun onion() = DishMesh(72,floatArrayOf(
            .048f,-.004f, .07f,-.004f, .072f,.001f, .072f,.011f, .071f,.014f,
            .068f,.015f, .056f,.015f, .05f,.014f, .048f,.012f, .048f,-.004f)
        ) { p,_,a ->
            p.radius += .0009f*sin(3f*a)+.0006f*cos(5f*a)
            p.y += .002f*cos(a)+.0006f*cos(7f*a)
        }
    }
}

internal class DishPose {
    var served = false
        private set
    var landed = false
        private set
    val lift = FloatArray(3)
    val squash = FloatArray(3)
    var onionY = 1.105f
        private set

    fun at(n:Float) {
        served = n >= 378f
        landed = n >= 420f
        for (i in lift.indices) {
            val t = n-(402f-3f*i)
            val u = ((t+21f)/21f).coerceIn(0f,1f)
            val spring = (t/8f).coerceIn(0f,1f)
            lift[i] = .115f*(1f-u*u)+.021f*4f*spring*(1f-spring)
            squash[i] = if (t < 0f || t > 22f) 1f else
                1f-.142f*exp(-.18f*t)*sin(.71f*t)
        }
        val t = (n-420f).coerceIn(0f,14f)
        onionY = 1.105f + .006f*sin(t*(PI.toFloat()/7f))*exp(-.2f*t)
    }
}
