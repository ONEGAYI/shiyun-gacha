package com.suian.shiyungacha

import java.io.File
import org.junit.Assert.*
import org.junit.Test
import org.junit.experimental.categories.Category

class AssetContractTest {
    private val dir = Original.stage

    @Category(BakedAssets::class)
    @Test fun assetsAreBuiltOutsideTheAndroidSources() {
        val generated = Original.generated
        val oldStage = File("src/main/assets/stage")
        assertFalse("不能从源码树打包旧的模型/纹理",oldStage.walkTopDown().any { it.isFile })
        val stageFiles = dir.walkTopDown().filter { it.isFile }.map {
            it.relativeTo(dir).invariantSeparatorsPath
        }.toSet()
        val expected = setOf(
            "assets.glb","lane.glb","bankField.rgba","cloud.rgba","grain.rgba",
            "drift.bin","optics.bin","rail.bin","shutter.bin","lettering.bin",
            "acting/acting.bin","acting/lead.bin","acting/egg.glb","acting/lid.glb",
            "acting/plate.glb","acting/shell.glb","acting/token.glb",
            "market/atbreakfast.glb","market/atlunch.glb","market/atdinner.glb",
            "market/noon.glb","market/night.glb","market/stalls.json",
            "market/bridge.webp","market/willow.webp","market/festival.webp"
        )
        assertEquals("制作目录只能有已约定的舞台文件，不能混入工程、缓存和临时帧", expected,stageFiles)
        assertEquals(1536L*896*4,File(dir,"bankField.rgba").length())
        for (name in listOf("fortune.webp","wordmark.webp")) {
            val path = "res/drawable-nodpi/$name"
            assertFalse(File("src/main",path).exists())
            assertTrue("没有生成 $name", File(generated,path).length()>4000)
        }
    }

    @Category(BakedAssets::class)
    @Test fun familyStageKeepsEveryShopAndOnlyItsRuntimeAssets() {
        org.junit.Assume.assumeTrue(BuildConfig.BUILD_TYPE == "probe")
        val home = File(Original.generated.parentFile, "storefront")
        val shops = Storefront.read(File(dir, "market/stalls.json").readText())
        val expected = mutableSetOf("assets/stage/market/stalls.json", "assets/stage/grain.rgba",
            "res/drawable-nodpi/wordmark.webp", "res/drawable-nodpi/fortune.webp")
        for (shop in shops.values) {
            expected += "assets/stage/${shop.hero}.glb"
            expected += "assets/stage/${shop.sides}.glb"
            expected += "assets/stage/market/${shop.horizon}.webp"
        }
        for (name in listOf("canal", "breath", "passage", "black", "vessel"))
            expected += "assets/materials/$name.filamat"
        val files = home.walkTopDown().filter { it.isFile }.toList()
        assertEquals(expected, files.map { it.relativeTo(home).invariantSeparatorsPath }.toSet())
        for (file in files) {
            val path = file.relativeTo(home).invariantSeparatorsPath
            assertTrue(path, file.length() > 0)
            if (!path.startsWith("assets/materials/"))
                assertArrayEquals(path, File(Original.generated, path).readBytes(), file.readBytes())
        }
    }

    @Test fun oldMixBelongsOnlyToTheOriginalScene() {
        val path = "res/raw/plunge.ogg"
        assertFalse("不能从源集读取上次混好的声轨",File("src/main",path).exists())
        if (BuildConfig.BUILD_TYPE == "probe") {
            assertEquals(0, BuildConfig.HOME_TRACK)
            assertFalse(File(Original.generated.parentFile, "storefront/$path").exists())
            return
        }
        val sound = File(Original.generated,path)
        val header = ByteArray(4)
        sound.inputStream().use { assertEquals(4,it.read(header)) }
        assertEquals("OggS",header.decodeToString())
    }

    @Category(BakedAssets::class)
    @Test fun realBakedMeshesDecode() {
        for ((name, vertices, tris) in listOf(Triple("assets",35416,59760), Triple("lane",82565,47035))) {
            val data = StageMesh.parse(File(dir, "$name.glb").readBytes())
            assertEquals(vertices,data.vertexCount)
            assertEquals(tris * 3,data.indexCount)
            assertEquals(12 * vertices,data.xyz.remaining())
            assertEquals(8 * vertices,data.uv.remaining())
            assertTrue(data.texture.size > 1000)
        }
    }
    @Category(BakedAssets::class)
    @Test fun railKeepsAnchorAndIndependentProjection() {
        val poses = Rail(File(dir,"rail.bin").readBytes())
        assertEquals(250,poses.count)
        val pose = FloatArray(Rail.STRIDE)
        for (t in 0..240) {
            poses.sample(t.toFloat(), pose)
            val eye = FloatArray(3) { pose[13+it] - pose[it] }
            fun dot(start:Int) = (0..2).sumOf { (eye[it]*pose[start+it]).toDouble() }
            assertEquals(pose[16].toDouble(), 360-pose[12]*dot(3)/dot(9),.02)
            assertEquals(pose[17].toDouble(), 800+pose[12]*dot(6)/dot(9),.02)
        }
        assertEquals(350.56f,pose[16],.1f)
        assertEquals(704.2f,pose[17],.1f)
        assertEquals(1536*1344*4, File(dir,"cloud.rgba").length().toInt())
        poses.sample(248f,pose)
        assertTrue(pose[28] < .2f)
        poses.sample(80f,pose)
        assertEquals(321f,pose[16], .2f)
        assertTrue(pose[24]>.9f)
        assertTrue(pose[38] > 1f)
        assertEquals(512*512*4, File(dir,"grain.rgba").length().toInt())
        for (t in 178..187) {
            poses.sample(t.toFloat(),pose)
            assertTrue(pose[14]>1.29f)
        }
    }
    @Test fun badHeaderIsRejected() {
        assertThrows(IllegalArgumentException::class.java) { StageMesh.parse(ByteArray(64)) }
    }
}
