package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackArchiveTest {
    @get:Rule val temp = TemporaryFolder()
    private val manifest = """{"format":1,"id":"@home/noodles","name":"面馆","version":"1.2.10","authors":["小郑"]}"""
    private val path = "assets/home/food/noodles/food.json"
    private val noodle = """{"name":"葱油拌面"}"""

    private fun zip(vararg entries: Pair<String, String>) = temp.newFile().apply {
        ZipOutputStream(outputStream()).use { out ->
            for ((name, text) in entries) {
                out.putNextEntry(ZipEntry(name))
                out.write(text.encodeToByteArray())
                out.closeEntry()
            }
        }
    }

    @Test fun twoFilesRegisterOneDishByPathNotPackageNameOrMenu() {
        val pack = PackArchive.read(zip(path to noodle, "manifest.json" to manifest))
        assertEquals("@home/noodles", pack.manifest.id)
        assertEquals("1.2.10", pack.manifest.version)
        assertEquals(listOf("小郑"), pack.manifest.authors)
        assertEquals(setOf("home:food/noodles"), pack.foods.keys)
        assertEquals("葱油拌面", pack.foods.getValue("home:food/noodles").name)
    }

    private fun reject(file: java.io.File) {
        assertThrows(java.io.IOException::class.java) { PackArchive.read(file) }
    }

    @Test fun strictNamesFieldsAndLimitsBeforePublishingAnything() {
        val invalid = listOf(
            manifest.replace("@home/", "@Home/"), manifest.replace("@home/", "home/"),
            manifest.replace("1.2.10", "1.2"), manifest.replace("1.2.10", "1.-1.0"),
            manifest.replaceFirst(":1", ":2"), manifest.replaceFirst(":1", ":\"1\""),
            manifest.replaceFirst(":1", ":1,\"format\":1"), manifest.replace("[\"小郑\"]", "[]"),
            manifest.dropLast(1) + ""","minEngineVersion":"1.0.1"}""",
            manifest.dropLast(1) + ""","dependencies":{"abc":"1.0.0"}}""",
            manifest.dropLast(1) + ""","script":"./x"}""",
            manifest + " ".repeat(65536),
        )
        for (bad in invalid) reject(zip("manifest.json" to bad, path to noodle))
        for (bad in listOf("""{"name":" "}""", """{"name":3}""", """{"name":"面","name":"粥"}""",
                """{"name":"面","tags":["面食"]}""", """{"name":"面","weight":3}""",
                """{"name":"面","groups":[]}""", """{"name":"面","aliases":[2]}"""))
            reject(zip("manifest.json" to manifest, path to bad))
        for (bad in listOf("menu.json", "../food.json", "/food.json", "assets/UP/food/a/food.json",
                "assets/home/../food/food.json", "assets/home/food/a/preview.webp", "run.sh"))
            reject(zip("manifest.json" to manifest, bad to noodle))
        reject(zip(path to noodle))
    }

    @Test fun badDirectoriesLocalNamesAndCrcAreRejected() {
        val data = zip("manifest.json" to manifest, path to noodle).readBytes()
        val text = data.toString(Charsets.ISO_8859_1)
        val offset = text.indexOf("PK\u0001\u0002")
        for (broken in listOf(data + data, data.copyOf(data.size - 1),
                data.clone().apply { this[offset + 16]++ }, data.clone().apply { this[offset + 24]++ },
                data.clone().apply { this[offset + 42]++ }, // 目录指向错误的本地头
                data.clone().apply { this[text.indexOf("manifest.json")]++ }))
            reject(temp.newFile().apply { writeBytes(broken) })
        val duplicate = zip("manifest.json" to manifest, "manifest.jsox" to manifest)
        duplicate.writeBytes(duplicate.readBytes().toString(Charsets.ISO_8859_1)
            .replace("manifest.jsox", "manifest.json").toByteArray(Charsets.ISO_8859_1))
        reject(duplicate)
    }
}
