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

    @Test fun glazedBowlHoldsCustardAndOneHollowRing() {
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
        var small = 1f
        var large = 0f
        DishMesh.onion().points { x,y,z ->
            small = min(small,hypot(x,z))
            large = max(large,hypot(x,z))
            assertTrue(y in -.008f.. .02f)
        }
        assertEquals(.048f,small,.002f)
        assertEquals(.072f,large,.002f)
    }

    @Test fun absolutePosesResetOnRewind() {
        val pose = DishPose()
        pose.at(500f)
        assertTrue(pose.served && pose.landed)
        pose.at(377.9f)
        assertFalse(pose.served || pose.landed)
        pose.at(401f)
        assertTrue(pose.served && !pose.landed)
        assertEquals(3, pose.lift.toSet().size)
        pose.at(419.9f)
        assertFalse(pose.landed)
        pose.at(420f)
        assertTrue(pose.landed)
        assertEquals(1.105f,pose.onionY,.0001f)
        pose.at(424f)
        assertTrue(pose.onionY > 1.105f)
        pose.at(510f)
        assertEquals(1.105f,pose.onionY,.0001f)
        assertTrue(pose.lift.all { it == 0f } && pose.squash.all { it == 1f })
    }
}
