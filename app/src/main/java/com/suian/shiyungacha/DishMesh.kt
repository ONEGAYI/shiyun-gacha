package com.suian.shiyungacha

import kotlin.math.*
import kotlin.random.Random

internal class DishMesh {
    private class Point(var radius: Float, var y: Float, var angle: Float) {
        var xOffset = 0f
        var zOffset = 0f
        var occlusion = 0f
    }

    val xyz:FloatArray
    val uv:FloatArray
    val indices:ShortArray

    // 肉末保留每个断面的法线，合成一次上传和绘制。
    private constructor(parts:List<DishMesh>) {
        val count = parts.sumOf { it.xyz.size/3 }
        require(count <= 65535)
        xyz = FloatArray(count*3)
        uv = FloatArray(count*2)
        indices = ShortArray(parts.sumOf { it.indices.size })
        var start = 0
        var face = 0
        for (part in parts) {
            part.xyz.copyInto(xyz,start*3)
            part.uv.copyInto(uv,start*2)
            for (i in part.indices) indices[face++] = (start+(i.toInt() and 65535)).toShort()
            start += part.xyz.size/3
        }
    }

    /** 以朝上的 y 轴为旋转轴；各圈依次从底向外、向上、再往里收。 */
    private constructor(
        sectors: Int,
        profile: FloatArray,
        horizontalAxis: Float? = null,
        deform: (Point,Int,Float) -> Unit = { _,_,_ -> }
    ) {
        val rings = profile.size/2
        xyz = FloatArray(sectors*rings*3)
        uv = FloatArray(sectors*rings*2)
        // 圆心只连一组三角扇；沿用原顶点布局和 UV，略去另一半零面积面片。
        val bands = (0 until rings-1).count { profile[2*it] != 0f } +
            (1 until rings).count { profile[2*it] != 0f }
        indices = ShortArray(sectors*bands*3)
        var face = 0
        for (i in 0 until rings) for (j in 0 until sectors) {
            val a = (2.0*PI*j/sectors).toFloat()
            val p = Point(profile[2*i],profile[2*i+1],a)
            deform(p,i,a)
            val k = i*sectors+j
            xyz[3*k] = p.radius*cos(p.angle)+p.xOffset
            xyz[3*k+1] = p.y
            xyz[3*k+2] = p.radius*sin(p.angle)+p.zOffset
            uv[2*k] = (p.occlusion*32f).roundToInt().toFloat()
            if (i == rings-1) continue
            val next = i*sectors+(j+1)%sectors
            if (profile[2*i] != 0f) {
                indices[face++] = k.toShort()
                indices[face++] = (k+sectors).toShort()
                indices[face++] = next.toShort()
            }
            if (profile[2*i+2] != 0f) {
                indices[face++] = next.toShort()
                indices[face++] = (k+sectors).toShort()
                indices[face++] = (next+sectors).toShort()
            }
        }
        // Gpu.shape 只有一对 UV。八面体投影压下法线，U 的整数位留给褶内遮蔽。
        for (i in 0 until rings) for (j in 0 until sectors) {
            val k = i*sectors+j
            // 水平撕碎的断面沿肉丝两端朝外，不能套用竖直旋转体的极点法线。
            if (horizontalAxis!=null && (i==0 || i==rings-1)) {
                val x = cos(horizontalAxis)
                val z = sin(horizontalAxis)
                val scale = (if (i==0) -.49f else .49f)/(abs(x)+abs(z))
                uv[2*k] += .5f+scale*x
                uv[2*k+1] = .5f+scale*z
                continue
            }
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

        private fun ramp(t:Float):Float {
            val u = t.coerceIn(0f,1f)
            return u*u*(3f-2f*u)
        }

        fun bun(index:Int): DishMesh {
            val center = buns[index]
            val pleats = 15-index
            val seam = .6f+2.2f*index
            val profile = floatArrayOf(
                0f,0f, .045f,0f, .085f,0f, .108f,0f, .122f,.003f, .138f,.012f,
                .152f,.027f, .163f,.047f, .170f,.068f, .173f,.089f, .173f,.109f,
                .170f,.128f, .165f,.146f, .158f,.162f, .149f,.177f, .139f,.190f,
                .127f,.202f, .114f,.213f, .100f,.223f, .086f,.231f, .073f,.238f,
                .061f,.244f, .051f,.250f, .043f,.256f, .036f,.261f, .030f,.264f,
                .024f,.264f, .019f,.261f, .015f,.254f, .012f,.245f, .010f,.237f,
                .007f,.232f, .004f,.230f, 0f,.229f)
            return DishMesh(pleats*14,profile) { p,i,a ->
                val r = p.radius
                val h = p.y
                // a 跟随同一道褶，几何经线一起拧向捏口，深沟不随圈数左右跳。
                val b = a+seam
                val turn = ramp((i-9)/19f)
                val spacing = .059f*sin(3f*b)+.037f*cos(5f*b)+.016f*sin(7f*b)
                p.angle = a+spacing-(.40f+.055f*index+.061f*sin(4f*b))*turn
                val lean = .010f*ramp((i-8)/15f)
                p.xOffset = lean*cos(seam)
                p.zOffset = lean*sin(seam)

                // 迎指侧隆起、背侧折入。长褶探到包肚，短褶止于肩头。
                val start = 9.9f+1.8f*sin(5f*b)+1.2f*cos(8f*b)
                val reach = ramp((i-start)/7f)*ramp(r/.060f)
                val phase = pleats*a
                val fold = .5f+.5f*cos(phase+.33f*(1f-cos(phase)))
                val valley = fold*fold*fold
                val strength = reach*(.85f+.18f*sin(6f*b)+.12f*cos(3f*b))
                val pinch = strength*(.006f+.004f*sin(phase)-.022f*valley)
                val bulge = .017f*cos(2f*b)+.011f*sin(3f*b+turn)+.006f*cos(5f*b)
                val mouth = ramp((i-20)/9f)
                val crease = mouth*(.22f*cos(2f*b)+.1f*sin(3f*b)+.08f*sin(6f*b))
                p.radius = r*(1f+bulge+crease)+pinch*(1f-ramp((i-9)/12f))
                val tilt = .005f*sin(b)+.003f*sin(4f*b)+.002f*cos(7f*b)
                val crown = turn*ramp(r/.022f)*(tilt+.006f*sin(3f*b)*mouth)
                val floor = plate(hypot(center.x+p.radius*cos(p.angle),center.z+p.radius*sin(p.angle)))
                p.y = h*(1f-.022f*index)+pinch*ramp((i-7)/9f)+crown+
                    floor*(1f-h/.095f).coerceAtLeast(0f)
                p.occlusion = .54f*valley*strength+.86f*ramp((i-25)/6f)
            }
        }

        fun bowl() = DishMesh(120,floatArrayOf(
            0f,.873f, .115f,.873f, .128f,.870f, .132f,.862f, .136f,.860f,
            .15f,.86f, .154f,.863f, .157f,.876f, .164f,.883f, .181f,.888f,
            .225f,.899f, .266f,.914f, .301f,.933f, .332f,.957f, .358f,.986f,
            .379f,1.019f, .397f,1.058f, .409f,1.099f, .415f,1.132f,
            // 口沿微外撇，卷唇从下方的细凹线过渡到接住窗光的圆顶。
            .416f,1.137f, .4156f,1.139f, .416f,1.141f, .419f,1.144f,
            .4206f,1.147f, .421f,1.150f, .4203f,1.153f, .4186f,1.156f,
            .416f,1.158f, .413f,1.159f, .410f,1.159f, .407f,1.158f,
            .404f,1.155f, .403f,1.152f, .402f,1.144f, .400f,1.134f,
            .393f,1.104f, .38f,1.063f, .357f,1.016f, .332f,.985f,
            .301f,.96f, .258f,.936f, .20f,.92f, .14f,.915f, 0f,.915f))

        fun egg() = DishMesh(112,floatArrayOf(
            .396f,1.112f, .394f,1.109f, .392f,1.107f, .389f,1.106f,
            .384f,1.1054f, .377f,1.1051f, .36f,1.105f
        )+FloatArray(40) { if (it%2==0) (19-it/2)*.018f else 1.105f }) { p,_,a ->
            // 蛋面几乎水平，靠碗壁的弯月面起伏更明显。
            val r = p.radius
            val x = r*cos(a)
            val z = r*sin(a)
            p.y += .00009f*sin(31f*x-8f*z)*cos(41f*z+13f*x)*ramp((r-.074f)/.05f)
            p.y += .0012f*ramp((r-.355f)/.04f)*(.62f*sin(11f*a)+.38f*cos(23f*a))
            // 按肉末的实际落点预烘附着影，避免逐像素循环。
            if (r < .26f) for (crumb in crumbs) {
                val dx = x-crumb.x-.004f
                val dz = z-crumb.z+.002f
                val w = crumb.width+.011f
                val d = (dx*dx+dz*dz)/(w*w)
                if (d < 1f) p.occlusion = max(p.occlusion,(1f-d)*(1f-d))
            }
        }

        private class Crumb(val x:Float,val z:Float,val length:Float,val width:Float,
                            val height:Float,val angle:Float,val curl:Float,val shade:Float,
                            val sliced:Boolean=false)

        // 几撮炒散的猪肉，前沿多放半截的短碎絮，缝隙间能看见酱汁。
        private val crumbs by lazy {
            val rng = Random(2137)
            fun pick(lo:Float,hi:Float) = lo+(hi-lo)*rng.nextFloat()
            val piles = listOf(Center(-.072f,-.028f),Center(-.051f,.031f),
                Center(-.031f,-.063f),Center(-.012f,-.018f),Center(.004f,.042f),
                Center(.036f,-.048f),Center(.046f,.011f),Center(.084f,.023f),
                Center(.073f,-.023f),Center(.032f,.068f),Center(-.031f,.074f))
            buildList {
                repeat(128) { i ->
                    val pile = piles[i%piles.size]
                    val a = pick(0f,6.283185f)
                    val scatter = i>=110
                    val r = when {
                        i<11 -> 0f
                        i<110 -> pick(.009f,.036f)
                        i<120 -> pick(.113f,.143f)
                        else -> pick(.15f,.209f)
                    }
                    val x = r*cos(a)+if (scatter) 0f else pile.x
                    val z = r*sin(a)+if (scatter) 0f else pile.z
                    val chip = scatter || i>=75
                    val length = if (chip) pick(.004f,.010f) else pick(.011f,.027f)
                    val width = if (chip) pick(.0026f,.006f) else pick(.005f,.012f)
                    val height = if (scatter) pick(.004f,.012f) else
                        min(1.55f*length,(.045f-.22f*hypot(x,z))*pick(.53f,1.03f))
                    val shade = if (chip && i%4==0) 0f else pick(.11f,.39f)
                    val angle = pick(0f,6.283185f)
                    val bend = pick(-.72f,.72f)
                    if ((x>.025f || z>.016f) && length>.0115f && abs(bend)>.43f) {
                        // 外沿长弯块横剁一刀；两截略微错开，短茬偶尔带一点肥肉。
                        val cut = .57f+.09f*abs(sin(angle))
                        val across = bend*width*.57f
                        fun slice(side:Float,share:Float,thickness:Float,tint:Float) {
                            val along = side*(1f-share)*length
                            val px = x+cos(angle)*along-sin(angle)*side*across
                            val pz = z+sin(angle)*along+cos(angle)*side*across
                            add(Crumb(px,pz,length*share,width*.92f,height*thickness,
                                angle+side*bend*.56f,0f,tint,sliced=true))
                        }
                        slice(-1f,cut,.77f,shade)
                        slice(1f,1f-cut,.55f,if (i%5==0) 0f else shade*.78f)
                    } else {
                        add(Crumb(x,z,length,width,height,angle,bend*length,shade))
                    }
                }
            }
        }

        fun mince():DishMesh {
            // 沿短肉丝横向扫过五个截面；一侧有断茬，另一侧翻起，中间撕出凹口。
            val section = floatArrayOf(0f,0f, 1f,.19f, .89f,.78f, .39f,1f,
                -.43f,.91f, -1f,.66f, -.84f,.16f)
            val profile = floatArrayOf(0f,-1f, .81f,-.84f, 1f,-.42f, .92f,0f,
                1f,.37f, .62f,.84f, 0f,1f)
            // 薄片的切口近乎垂直，保留平顶和两个棱角，不沿用弯肉丝的两头收尖。
            val cutSection = floatArrayOf(0f,0f, 1f,.14f, .94f,.93f,
                .03f,1f, -.87f,.84f, -.97f,.15f)
            val cutProfile = floatArrayOf(0f,-1f, 1f,-.92f, .92f,0f, .76f,.83f, 0f,1f)
            return DishMesh(crumbs.map { c ->
                val cosA = cos(c.angle)
                val sinA = sin(c.angle)
                val contour = if (c.sliced) cutSection else section
                val spine = if (c.sliced) cutProfile else profile
                val sides = contour.size/2
                val notch = if (c.sliced) 2 else 2+(c.angle*5f).toInt()%3
                DishMesh(sides,spine,c.angle) { p,i,a ->
                    val j = 2*(a*sides/(2f*PI.toFloat())).roundToInt()
                    val t = p.y
                    val edge = contour[j]
                    val split = if (i!=notch || edge<=0f) 1f else if (c.sliced) .68f else .35f
                    val u = t*c.length
                    val v = c.curl*(t*t-.32f)+edge*p.radius*c.width*split
                    val end = i==0 || i==spine.size/2-1
                    val top = if (end) .38f else contour[j+1]
                    val ridge = when {
                        end -> 1f
                        c.sliced -> .92f+.09f*t*cos(c.angle)
                        else -> .93f+.14f*sin(i*4.2f+c.angle)+.085f*cos(a*2f+c.angle)
                    }
                    p.xOffset = c.x+u*cosA-v*sinA
                    p.zOffset = c.z+u*sinA+v*cosA
                    p.y = top*c.height*ridge-.0018f*(1f-top)
                    p.occlusion = c.shade+.42f*(1f-top)
                    p.radius = 0f
                }
            })
        }
    }
}

internal class DishPose {
    var served = false
        private set
    val lift = FloatArray(3)
    val squash = FloatArray(3)

    fun at(n:Float) {
        served = n >= 378f
        for (i in lift.indices) {
            val t = n-(402f-3f*i)
            val u = ((t+21f)/21f).coerceIn(0f,1f)
            val spring = (t/8f).coerceIn(0f,1f)
            lift[i] = .115f*(1f-u*u)+.021f*4f*spring*(1f-spring)
            squash[i] = if (t < 0f || t > 22f) 1f else
                1f-.142f*exp(-.18f*t)*sin(.71f*t)
        }
    }
}
