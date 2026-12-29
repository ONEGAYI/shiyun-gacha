package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackTrayTest {
    @get:Rule val temp = TemporaryFolder()
    private val path = "assets/teahouse/food/egg/model.tray"
    private val atlas = java.util.Base64.getDecoder().decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4f50BAASvAdfA0BA+AAAAAElFTkSuQmCC")

    // 独立构造两片不共享 UV 的三角面；旧盘还可以只有颜色，或一张内嵌图。
    private fun model(legacy: Boolean = false, plain: Boolean = false): ByteArray {
        val b = ByteBuffer.allocate(512).order(ByteOrder.LITTLE_ENDIAN)
        b.put((if (legacy) "TR01" else "TR02").toByteArray()).putInt(6).putInt(6)
        b.putInt(if (!legacy) 2 else if (plain) 0 else atlas.size)
        for (i in 0..1) {
            for (x in listOf(-.5f, 0f, .5f)) {
                b.putFloat(x).putFloat(i * .1f).putFloat(if (x == 0f) -.5f else .5f)
                b.putFloat(0f).putFloat(1f).putFloat(0f)
                b.putFloat(1f).putFloat(.9f).putFloat(.8f)
                b.putFloat(.3f).putFloat(.88f).putFloat(i.toFloat())
                b.putFloat(if (plain) -1f else x + .5f).putFloat(if (plain) .8f else .6f)
            }
        }
        for (i in 0..5) b.putInt(i)
        if (legacy) {
            if (!plain) b.put(atlas)
        } else {
            for ((name, layout) in listOf("plate" to "", "egg" to "egg-v1")) {
                b.putInt(3).put(name.length.toByte()).put(layout.length.toByte()).put(if (plain) 0 else 1)
                b.put(name.toByteArray()).put(layout.toByteArray())
            }
        }
        return b.array().copyOf(b.position())
    }

    private fun read(model: ByteArray, verify: (String, ByteArray) -> Unit = { _, _ -> fail("不应解码图片") }): ResourcePack {
        val file = temp.newFile()
        ZipOutputStream(file.outputStream()).use { out ->
            out.putNextEntry(ZipEntry("manifest.json"))
            out.write("""{"format":1,"id":"@teahouse/egg","name":"茶馆","version":"1.0.0","authors":["甲"]}""".toByteArray())
            out.closeEntry()
            out.putNextEntry(ZipEntry(path))
            out.write(model)
            out.closeEntry()
        }
        return PackArchive.read(file, verify)
    }

    @Test fun legacyAtlasIsOneImageAndPlainVerticesDoNotNeedAnImage() {
        var images = 0
        val pack = read(model(legacy = true)) { image, bytes ->
            images++
            assertTrue(image.endsWith(".png"))
            assertArrayEquals(atlas, bytes)
        }
        assertEquals(1, images)
        assertArrayEquals(model(legacy = true), pack.bytes(path))
        assertTrue(pack.modelSlots.getValue(path).isEmpty())
        assertTrue(read(model(legacy = true, plain = true)).foods.isEmpty())
    }

    @Test fun newMeshMayArriveAloneWithoutRegisteringADish() {
        val pack = read(model())
        assertTrue(pack.foods.isEmpty())
        assertArrayEquals(model(), pack.bytes(path))
        assertEquals(listOf(TraySlot("plate", null, 0, 3, true), TraySlot("egg", "egg-v1", 3, 3, true)),
            pack.modelSlots.getValue(path))
        assertNull(PackLibrary(listOf(pack)).tray("teahouse:food/egg"))
    }

    @Test fun partialPngIsNotAValidEmbeddedAtlasEvenIfTheDecoderAcceptsThePixels() {
        val valid = model(legacy = true)
        for (broken in listOf(valid.copyOf(valid.size - 1), valid + byteArrayOf(0))) {
            ByteBuffer.wrap(broken).order(ByteOrder.LITTLE_ENDIAN).putInt(12, broken.size - 376)
            val error = assertThrows(PackError::class.java) { read(broken) { _, _ -> } }
            assertTrue(error.message!!.contains("PNG"))
        }
    }

    @Test fun sameFoodIdPicksUpTheModelAndIndependentTexturesWithoutRewritingTheMenu() {
        fun pack(artifact: Boolean): ResourcePack {
            val file = temp.newFile()
            ZipOutputStream(file.outputStream()).use { zip ->
                fun add(key: String, bytes: ByteArray) {
                    zip.putNextEntry(ZipEntry(key))
                    zip.write(bytes)
                    zip.closeEntry()
                }
                val id = if (artifact) "surface" else "egg"
                add("manifest.json", """{"format":1,"id":"@teahouse/$id","name":"茶馆","version":"1.0.0","authors":["甲"]}""".toByteArray())
                val dir = path.substringBeforeLast('/')
                if (artifact) {
                    add(path, model())
                    add("$dir/textures/egg.png", atlas)
                } else add("$dir/food.json", """{"name":"卤蛋"}""".toByteArray())
            }
            return PackArchive.read(file) { _, _ -> }
        }
        val id = "teahouse:food/egg"
        val definition = pack(false)
        val before = PackLibrary(listOf(definition))
        val after = PackLibrary(listOf(pack(true), definition))
        assertEquals(before.foods, after.foods)
        assertNull(before.tray(id))
        assertNull(after.tray(null))
        assertNull(after.tray("other:food/egg"))
        val tray = after.tray(id)!!
        assertEquals(6, tray.mesh.indexCount)
        assertNull(tray.texture(tray.mesh.slots.first()))
        assertArrayEquals(atlas, tray.texture(tray.mesh.slots.last()))
    }

    @Test fun rejectBrokenSlotsGeometryAndLimitsWithTheModelPath() {
        fun change(offset: Int, n: Int) =
            ByteBuffer.wrap(model()).order(ByteOrder.LITTLE_ENDIAN).putInt(offset, n).array()
        val start = 16 + 56 * 6
        val slots = start + 24
        for (bad in listOf(
            change(4, 65536), change(8, 225003), change(12, 17), change(12, 0),
            change(16, Float.NaN.toRawBits()), change(20, (-.2f).toRawBits()),
            change(16 + 4*4, 0), change(16 + 10*4, 2f.toRawBits()),
            change(16 + 11*4, 1f.toRawBits()), change(16 + 12*4, 2f.toRawBits()),
            change(start, 6), change(start, -1), change(start, 1), change(slots, 6),
            model().apply { this[slots + 7] = '/'.code.toByte() },
            model().apply { this[slots + 6] = 0 }, model() + byteArrayOf(1), model().dropLast(1).toByteArray()
        )) {
            val e = assertThrows(PackError::class.java) { read(bad) }
            assertTrue(e.message.orEmpty(), e.message!!.contains(path))
        }
    }
}
