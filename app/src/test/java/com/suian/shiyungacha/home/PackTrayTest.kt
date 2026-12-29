package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackTrayTest {
    @get:Rule val temp = TemporaryFolder()
    private val path = "assets/teahouse/food/egg/model.tray"
    private val id = "teahouse:food/egg"
    private val dir = "assets/teahouse/food/egg/"
    private val egg = dir + "textures/egg.png"
    private val plate = dir + "textures/plate.png"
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
            for ((name, layout) in listOf("plate" to "", "egg" to if (plain) "" else "egg-v1")) {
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

    private fun layer(name: String, vararg files: Pair<String, ByteArray>, layouts: String? = null): ByteArray {
        val data = ByteArrayOutputStream()
        ZipOutputStream(data).use { zip ->
            fun put(path: String, bytes: ByteArray) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(bytes)
                zip.closeEntry()
            }
            val extra = layouts?.let { ""","textureLayouts":$it""" }.orEmpty()
            put("manifest.json", """{"format":1,"id":"@tea/$name","version":"1.0.0",
                "name":"$name","authors":["甲"]$extra}""".encodeToByteArray())
            for ((key, bytes) in files) put(key, bytes)
        }
        return data.toByteArray()
    }

    private fun load(bytes: ByteArray): ResourcePack {
        val file = temp.newFile()
        file.writeBytes(bytes)
        return PackArchive.read(file) { _, _ -> }
    }

    private val definition = (dir + "food.json") to """{"name":"茶叶蛋"}""".encodeToByteArray()

    @Test fun skipIncompatibleTopThenReplaceOnlyEggKeepingThisMealsPlateAndIdentity() {
        val base = load(layer("low", definition, path to model(), egg to byteArrayOf(1), plate to byteArrayOf(2)))
        val red = load(layer("mid", egg to byteArrayOf(3), layouts = """{"$egg":"egg-v1"}"""))
        val other = load(layer("high", egg to byteArrayOf(4), layouts = """{"$egg":"egg-v2"}"""))
        val table = PackLibrary(listOf(other, red, base))
        val trace = table.trace(other, egg)
        assertSame(red, trace.winner)
        for (detail in listOf("@tea/high", "egg", "布局", "egg-v1", "egg-v2"))
            assertTrue(detail, trace.waiting.orEmpty().contains(detail))
        assertEquals(listOf(base), table.trace(red, egg).replaces)
        assertEquals(mapOf(egg to red, plate to base, path to base, definition.first to base), table.origins(id))
        val tray = table.tray(id)!!
        val (plateSlot, eggSlot) = tray.mesh.slots
        assertArrayEquals(byteArrayOf(2), tray.texture(plateSlot))
        assertArrayEquals(byteArrayOf(3), tray.texture(eggSlot))
        for (index in listOf(null, 2)) {
            val next = table.arranged(table.order.place("@tea/mid", index))
            assertSame(base, next.provider(egg))
            assertArrayEquals(byteArrayOf(1), next.tray(id)!!.texture(eggSlot))
            assertEquals(table.foods, next.foods)
            assertArrayEquals(byteArrayOf(3), tray.texture(eggSlot))
        }
    }

    @Test fun noDeclaredLayoutIsNotAConflictButMissingUvAndLegacyAtlasAreNotSlots() {
        val lower = load(layer("low", definition, path to model(), egg to byteArrayOf(1),
            layouts = """{"$egg":"old"}"""))
        val defaults = PackLibrary(listOf(lower))
        assertNull(defaults.provider(egg))
        val tray = defaults.tray(id)!!
        assertNull(tray.texture(tray.mesh.slots.last()))
        val upper = load(layer("high", egg to byteArrayOf(3), plate to byteArrayOf(4),
            layouts = """{"$plate":"new"}"""))
        val open = PackLibrary(listOf(upper, lower))
        assertSame(upper, open.provider(egg)) // 不能借用下层的 old 标记
        assertSame(upper, open.provider(plate)) // 模型的 plate 没有声明布局
        val legacy = load(layer("legacy", path to model(legacy = true)))
        val plain = load(layer("plain", path to model(plain = true)))
        for ((pack, message) in listOf(legacy to "TR01", plain to "UV")) {
            val library = PackLibrary(listOf(upper, pack, lower))
            assertNull(library.provider(egg))
            assertTrue(library.trace(upper, egg).waiting.orEmpty().contains(message))
            assertArrayEquals(pack.bytes(path), library.tray(id)!!.bytes)
        }
    }

    @Test fun layoutsAreValidOnlyForThisPacksExactTexturePaths() {
        for (bad in listOf("[]", """{"egg.png":"a"}""", """{"$plate":"a"}""",
            """{"$path":"a"}""", """{"$egg":3}""", """{"$egg":"前 "}""",
            """{"$egg":"a\nb"}""", """{"$egg":"${"图".repeat(86)}"}""")) {
            val error = assertThrows(PackError::class.java) {
                load(layer("bad", path to model(), egg to atlas, layouts = bad))
            }
            assertTrue(error.message.orEmpty(), error.message!!.contains("manifest.json"))
            assertTrue(error.message.orEmpty(), error.message!!.contains("textureLayouts"))
        }
        load(layer("ok", egg to atlas, layouts = """{"$egg":"${"图".repeat(85)}"}"""))
    }

    @Test fun oldAtlasIsKeptAsAWholeAndColorOnlyMeshesNeverReadAnUnmatchedTexture() {
        val overlay = load(layer("red", egg to byteArrayOf(8)))
        val legacy = load(layer("legacy", definition, path to model(legacy = true)))
        val old = PackLibrary(listOf(overlay, legacy))
        var calls = 0
        val preview = old.modelPreview(id) { bytes ->
            calls++
            assertArrayEquals(atlas, bytes)
            TrayPixels(1, 1, intArrayOf(0xffff0000.toInt()))
        }!!
        assertEquals(1, calls)
        val center = preview.height / 2 * preview.width + preview.width / 2
        assertTrue((preview.argb[center] shr 16 and 255) > 64)
        assertTrue((preview.argb[center] shr 8 and 255) < 32)
        val plain = load(layer("plain", definition, path to model(plain = true)))
        val vertex = PackLibrary(listOf(overlay, plain)).modelPreview(id) { error("没有 UV 不读取贴图") }!!
        assertTrue((vertex.argb[center] shr 8 and 255) > 64)
        val card = load(layer("card", definition, dir + "preview.webp" to byteArrayOf(7)))
        val withoutModel = PackLibrary(listOf(overlay, card))
        assertNull(withoutModel.modelPreview(id) { error("图片签不是模型") })
        assertArrayEquals(byteArrayOf(7), withoutModel.preview(id))
    }

    @Test fun cachedModelStillUsesTheVisibleEggAndPlateNotTheOldPreviewEvenAfterOfflineRestart() {
        val folder = temp.newFolder()
        var fail = false
        fun open() = PackStore(folder) { _, _ -> if (fail) throw PackError("校验被打断") }
        val store = open()
        fun add(bytes: ByteArray) = store.preview(bytes.inputStream()).use { store.install(it) }
        val before = add(layer("base", definition, path to model(), egg to byteArrayOf(1), plate to byteArrayOf(2),
            dir + "preview.webp" to byteArrayOf(9)))
        val after = add(layer("blue", egg to byteArrayOf(3)))
        fun shoot(library: PackLibrary) = library.modelPreview(id) { data ->
            val rgb = when (data.single().toInt()) {
                1 -> 0xff0000
                2 -> 0x00ff00
                3 -> 0x0000ff
                else -> error("不能读取旧图")
            }
            TrayPixels(1, 1, intArrayOf(rgb or 0xff000000.toInt()))
        }!!
        val red = shoot(before)
        val blue = shoot(after)
        assertSame(blue, shoot(after))
        val middle = blue.height / 2 * blue.width + blue.width / 2
        assertTrue(red.argb[middle] and 255 < 32 && (red.argb[middle] shr 16 and 255) > 64)
        assertTrue(blue.argb[middle] and 255 > 64 && (blue.argb[middle] shr 16 and 255) < 32)
        val green = blue.argb.indices.filter { (blue.argb[it] shr 8 and 255) > 64 }
        assertTrue(green.size > 100)
        assertTrue(green.all { red.argb[it] == blue.argb[it] })
        val off = after.order.place("@tea/blue", null)
        assertArrayEquals(red.argb, shoot(after.arranged(off)).argb)
        assertSame(blue, shoot(store.open()))
        fail = true
        assertThrows(PackError::class.java) { store.apply(after, off) }
        assertSame(blue, shoot(store.open()))
        fail = false
        assertArrayEquals(blue.argb, shoot(open().open()).argb)
        assertArrayEquals(red.argb, shoot(store.apply(after, off)).argb)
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
