package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import kotlin.math.*

class DishMeshTest {
    private fun DishMesh.points(check: (Float,Float,Float) -> Unit) {
        assertTrue(xyz.size/3 in 3..65535)
        assertEquals(xyz.size/3*2, uv.size)
        assertTrue(uv.all { it.isFinite() })
        assertTrue(indices.isNotEmpty() && indices.size%3 == 0)
        assertTrue(indices.all { (it.toInt() and 65535) < xyz.size/3 })
        for (i in xyz.indices step 3) check(xyz[i],xyz[i+1],xyz[i+2])
    }

    @Test fun threeBunsHavePleatsAndStandApartOnThePlate() {
        val buns = DishMesh.buns
        assertEquals(3,buns.size)
        val radii = buns.mapIndexed { i, bun ->
            var radius = 0f
            var contact = 0
            var peak = 0f
            val folds = BooleanArray(36)
            DishMesh.bun(i).points { x,y,z ->
                val r = hypot(x,z)
                radius = max(radius,r)
                peak = max(peak,y)
                val gap = y - DishMesh.plate(hypot(x+bun.x,z+bun.z))
                assertTrue(gap >= -.0001f)
                if (gap < .0005f) contact++
                if (r in .038f.. .09f && y > .215f)
                    folds[((atan2(z,x) / PI + 1)*18).toInt()%36] = true
            }
            assertTrue(contact > 50)
            assertTrue(peak in .24f.. .31f && folds.all { it })
            assertTrue(radius in .16f.. .18f)
            assertTrue(hypot(bun.x,bun.z)+radius < .436f)
            radius
        }
        for (i in buns.indices) for (j in 0 until i) {
            val a=buns[i]
            val b=buns[j]
            assertTrue(hypot(a.x-b.x,a.z-b.z) > radii[i]+radii[j])
        }
    }

    @Test fun shadowAndCustardFaceTheCameraAbove() {
        for (mesh in listOf(DishMesh.shadow(),DishMesh.egg())) {
            var area = 0f
            for (i in mesh.indices.indices step 3) {
                val a = 3*mesh.indices[i].toInt()
                val b = 3*mesh.indices[i+1].toInt()
                val c = 3*mesh.indices[i+2].toInt()
                val p = mesh.xyz
                area += (p[b+2]-p[a+2])*(p[c]-p[a]) - (p[b]-p[a])*(p[c+2]-p[a+2])
            }
            assertTrue("上表面朝向错误，投影面积为 ${area/2}",area/2 > .45f)
        }
    }

    @Test fun glazedBowlHoldsCustardAndMincedPork() {
        var outer = 0f
        var bottom = Float.MAX_VALUE
        var lip = 0f
        DishMesh.bowl().points { x,y,z ->
            outer = max(outer,hypot(x,z))
            bottom = min(bottom,y)
            lip = max(lip,y)
        }
        assertEquals(.421f,outer,.0001f)
        assertEquals(.86f,bottom,.0001f)
        assertTrue(lip > 1.105f)
        DishMesh.egg().points { x,y,z ->
            assertTrue(hypot(x,z) < outer)
            if (hypot(x,z) < .32f) assertEquals(1.105f,y,.0001f)
        }
        var peak = 0f
        var edge = 0f
        DishMesh.mince().points { x,y,z ->
            edge = max(edge,hypot(x,z))
            peak = max(peak,y)
            assertTrue(y >= -.005f)
        }
        assertTrue(peak in .035f.. .052f)
        assertTrue(edge in .175f.. .245f)
    }

    @Test fun extraDishesFollowTheMorningPlateAndTheSameLandingInsteadOfIndependentBounces() {
        val pose=DishPose()
        val track=FloatArray(93)
        track[57]=-.074f; track[58]=.894f; track[59]=-.24f
        track[74]=1.92f
        pose.at(377.9f,track)
        assertFalse(pose.served)
        pose.at(388f,track)
        assertTrue(pose.served)
        assertEquals(-.074f,pose.x,.0001f)
        assertEquals(.894f,pose.floor,.0001f)
        assertEquals(-.24f,pose.z,.0001f)
        assertTrue(pose.lift>.78f)
        track[74]=1.1302f
        pose.at(402f,track)
        assertEquals(0f,pose.lift,.0001f)
        track[57]=.024f; track[59]=.29f
        track[74]=1.096f
        pose.at(461f,track)
        assertEquals(.024f,pose.x,.0001f)
        assertEquals(.29f,pose.z,.0001f)
        assertEquals(0f,pose.lift,0f)
        pose.at(377f,track)
        assertFalse(pose.served)
    }

    @Test fun pinchedSeamsAreOffCentreAndShadedWithoutBlackClipping() {
        for (i in DishMesh.buns.indices) {
            val mesh = DishMesh.bun(i)
            val pit = mesh.xyz.size/3-1 // 顶心收口，与底心分别位于剖面的两端
            val offset = hypot(mesh.xyz[3*pit],mesh.xyz[3*pit+2])
            assertTrue("包子 $i 收口偏移 $offset",offset in .005f.. .018f)
            assertTrue(floor(mesh.uv[2*pit]) >= 23f)
            assertTrue((0 until mesh.xyz.size/3).all { floor(mesh.uv[2*it]) in 0f..32f })
        }
    }

    @Test fun tenderCustardCurvesUpToTheGlaze() {
        val interior = mutableListOf<Float>()
        val lip = mutableListOf<Float>()
        val egg = DishMesh.egg().xyz
        for (k in egg.indices step 3) {
            when (hypot(egg[k],egg[k+2])) {
                in .08f.. .32f -> interior.add(egg[k+1])
                in .391f.. .398f -> lip.add(egg[k+1])
            }
        }
        assertTrue("蛋面不能从边沿直接拉到一个圆心",interior.isNotEmpty())
        assertTrue(interior.max()-interior.min() in .00006f.. .0002f)
        assertTrue(lip.max()-interior.max() in .005f.. .01f)
    }

    @Test fun mincedPorkHasManyGroundedCrumbsAndASparseFringe() {
        val mesh = DishMesh.mince()
        assertArrayEquals(mesh.xyz,DishMesh.mince().xyz,0f)
        assertTrue((0 until mesh.uv.size/2).all { mesh.uv[2*it+1] in 0f..1f })
        // 按连通面找每块肉，不能用一个整饼加几个点冒充。
        val root = IntArray(mesh.xyz.size/3) { it }
        fun group(i:Int):Int = if (root[i]==i) i else group(root[i])
        for (i in mesh.indices.indices step 3) {
            val a = group(mesh.indices[i].toInt())
            root[group(mesh.indices[i+1].toInt())] = a
            root[group(mesh.indices[i+2].toInt())] = a
        }
        val chunks = root.indices.groupBy { group(it) }.values
        assertTrue("肉末还需剁细",chunks.size >= 110)
        // 每片的首尾是两个切口中心。前沿和右侧长肉片的贴底线不能弯成腰果。
        val p = mesh.xyz
        for (part in chunks) {
            val a = 3*part.first()
            val b = 3*part.last()
            val dx = p[b]-p[a]
            val dz = p[b+2]-p[a+2]
            val chord = hypot(dx,dz)
            if (chord <= .023f) continue
            for (k in part) {
                val i = 3*k
                if (p[i+1] > -.0017f || (p[i] < .035f && p[i+2] < .025f)) continue
                val bend = abs(dx*(p[i+2]-p[a+2])-dz*(p[i]-p[a]))/chord
                assertTrue("前沿长片弯曲过深：弦长 $chord，偏移 $bend",bend < .23f*chord)
            }
        }
        val span = chunks.map { part ->
            max(part.maxOf { mesh.xyz[3*it] }-part.minOf { mesh.xyz[3*it] },
                part.maxOf { mesh.xyz[3*it+2] }-part.minOf { mesh.xyz[3*it+2] })
        }
        assertTrue("主堆应带碎屑",span.count { it < .018f } >= 30)
        assertTrue("粗细不能雷同",span.max() > 4f*span.min())
        var core = 0
        var fringe = 0
        val peaks = chunks.map { part ->
            assertTrue(part.minOf { mesh.xyz[3*it+1] } < -.0001f)
            val r = part.maxOf { hypot(mesh.xyz[3*it],mesh.xyz[3*it+2]) }
            if (r < .125f) core++
            if (r > .155f) fringe++
            part.maxOf { mesh.xyz[3*it+1] }
        }
        assertTrue(peaks.min() > .002f && peaks.max() > 3f*peaks.min())
        assertTrue(core > chunks.size*2/3 && fringe in 4..15)
        val egg = DishMesh.egg()
        assertTrue((0 until egg.uv.size/2).any { egg.uv[it*2] >= 10f })
        for (k in 0 until egg.uv.size/2) {
            if (hypot(egg.xyz[3*k],egg.xyz[3*k+2])>.26f) assertTrue(egg.uv[2*k] < 1f)
        }
    }

    @Test fun meshesStayInBudgetWithoutCollapsedTriangles() {
        val buns = DishMesh.buns.indices.map { DishMesh.bun(it) } + DishMesh.shadow()
        val bowl = listOf(DishMesh.bowl(), DishMesh.egg(), DishMesh.mince())
        assertTrue(buns.sumOf { it.indices.size/3 } <= 45000)
        assertTrue(bowl.sumOf { it.indices.size/3 } <= 25000)
        for (mesh in buns+bowl) {
            val p = mesh.xyz
            for (i in mesh.indices.indices step 3) {
                val a = 3*mesh.indices[i].toInt()
                val b = 3*mesh.indices[i+1].toInt()
                val c = 3*mesh.indices[i+2].toInt()
                val x = (p[b+1]-p[a+1])*(p[c+2]-p[a+2])-(p[b+2]-p[a+2])*(p[c+1]-p[a+1])
                val y = (p[b+2]-p[a+2])*(p[c]-p[a])-(p[b]-p[a])*(p[c+2]-p[a+2])
                val z = (p[b]-p[a])*(p[c+1]-p[a+1])-(p[b+1]-p[a+1])*(p[c]-p[a])
                assertTrue("退化三角形 $a,$b,$c",x*x+y*y+z*z > 0f)
            }
        }
    }
}
