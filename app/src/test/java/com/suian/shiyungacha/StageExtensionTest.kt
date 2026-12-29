package com.suian.shiyungacha

import java.io.File
import kotlin.math.abs
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

@Category(BakedAssets::class)
class StageExtensionTest {
    private val stage = Original.stage
    private fun table() = Storefront.read(File(stage, "market/stalls.json").readText())

    @Test fun everyRecipeRendersOnBothSidesOfAnyOtherRecipe() {
        val shops = table()
        for (meal in Meal.entries) {
            val slot = shops.getValue(meal.name)
            assertTrue(File(stage, "market/${slot.horizon}.webp").length() > 4000)
            assertTrue(slot.scale in .5f..1.5f)
        }
        assertEquals(3,shops.values.map { it.hero }.toSet().size)
        // 同场景相邻、反向、以及中间按住后转向都只改变一维坐标。
        val list = listOf("DINNER","LUNCH","LUNCH","BREAKFAST").map(shops::getValue)
        for (i in 0..300) {
            val pos = i/100f
            val a = Arcade.sample(pos,list.size)
            val b = Arcade.sample(list.lastIndex-pos,list.size)
            assertEquals(a.x(a.left),-b.x(list.lastIndex-a.left),.001f)
            assertEquals(a.recess(a.right),b.recess(list.lastIndex-a.right),.001f)
        }
    }

    @Test fun allKitchenObjectsHaveRealMeshesAndColor() {
        val shops = table()
        val meshes = shops.values.flatMap { listOf(it.hero,it.sides) } +
            listOf("shell","lid","plate","egg","token").map { "acting/$it" }
        for (name in meshes) {
            val obj = StageMesh.parse(File(stage,"$name.glb").readBytes())
            assertTrue(name,obj.indexCount >= 90 && obj.indexCount%3 == 0)
            assertTrue(name,obj.texture.isNotEmpty())
        }
    }

    @Test fun lensJoinsAtTheHandleAndGlassBeatReleasesTheLid() {
        val sky = Rail(File(stage,"rail.bin").readBytes())
        val acting = Rail(File(stage,"acting/acting.bin").readBytes(),240,471,Rail.ACTING)
        val s = FloatArray(sky.stride)
        val a = FloatArray(acting.stride)
        sky.sample(240f,s)
        acting.sample(240f,a)
        for (i in 0..11) assertEquals("F240[$i]",s[i],a[i],.004f)
        assertEquals(s[12],a[12],2f)
        val z = mutableListOf<Float>()
        for (f in 240..471) {
            acting.sample(f.toFloat(),a)
            assertTrue(a[12] > 1f)
            for (j in 0..4) assertEquals(1f, a[13+16*j+15], .001f)
            if (f in 287..373) z.add(a[13+16+13])
        }
        assertTrue(abs(z[20]-z[84]) > .15f)
    }

    @Test fun doNotReplaceTheSourceFlashCutOrRetimeTheStrugglingLid() {
        val lead=Rail(File(stage,"acting/lead.bin").readBytes(),87,239,32)
        val late=Rail(File(stage,"acting/acting.bin").readBytes(),240,471,Rail.ACTING)
        val pose=FloatArray(late.stride)
        val p=FloatArray(3)
        for(n in 87..471) {
            if(n<240) lead.sample(n.toFloat(),pose) else {
                late.sample(n.toFloat(),pose)
                Original.compare(pose,n)
            }
            val v=Original.rows[n]
            if(n<=374) {
                // 笼盖网格使用 F196 世界基准，不能丢掉触梁前两次抬盖。
                val start=if(n<240) 16 else 29
                val rest=Original.rows[196]
                for (j in 0..2){
                    val actual=pose[start+j]*rest[20]+pose[start+j+4]*rest[21]+
                        pose[start+j+8]*rest[22]+pose[start+j+12]
                    assertEquals("F$n 笼盖[$j]",v[j+20],actual,.00005f)
                }
            }
            if(n>=378) {
                Sensor.project(pose,3,0f,0f,0f,p)
                assertEquals("F$n 蛋X",v[23],p[0],.2f)
                assertEquals("F$n 蛋Y",v[24],p[1],.2f)
            }
        }
    }

    @Test fun thePostImpactCameraIncludesTheOriginalCut() {
        val sequence = Rail(File(stage,"acting/acting.bin").readBytes(),240,471,Rail.ACTING)
        val p=FloatArray(sequence.stride)
        for(n in 240..471) {
            sequence.sample(n.toFloat(),p)
            Original.compare(p,n)
        }
    }
}
