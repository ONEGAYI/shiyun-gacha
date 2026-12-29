package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.io.DataInputStream
import java.io.File
import java.io.IOException
import java.io.OutputStream
import java.io.RandomAccessFile
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.UUID
import java.util.concurrent.CancellationException
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipInputStream
import java.util.zip.ZipOutputStream

internal const val MENU_FILE_NAME_LIMIT = 4096

internal class MenuFileError(message: String) : IOException(message)

/** 照片只按包内编号索引，不是本机的签面文件名。 */
internal data class MenuParcel(val menu: MealMenu, val photos: Map<String, ByteArray>)

internal object MenuArchive {
    const val MAX_FILE_BYTES = 32 * 1024 * 1024
    const val MAX_PHOTO_BYTES = 2 * 1024 * 1024
    private const val MAX_UNPACKED_BYTES = 24 * 1024 * 1024
    private const val MAX_MANIFEST_BYTES = 2 * 1024 * 1024
    private const val MAX_DISHES = 512
    private const val MAX_PORTIONS = 512
    private const val MAX_CATEGORIES = 128
    private const val MANIFEST = "menu.json"
    private const val FORMAT = "shiyun-menu"
    private const val VERSION = 1
    // 保留读写入口的目录参数，但 v1 的编号、模型和名称只能按当年的 21 项校验。
    private val foods = LegacyFoods.menuZipV1.associateBy { it.key }

    private fun photoKey(index: Int) = "photos/$index.jpg"

    private fun ensure(valid: Boolean, message: String = "菜单文件内容不完整或已损坏") {
        if (!valid) throw MenuFileError(message)
    }

    private class Budget {
        private var total = 0L

        fun add(name: String, length: Long) {
            ensure(length > 0, "菜单内容或照片签面缺失")
            if (name == MANIFEST) ensure(length <= MAX_MANIFEST_BYTES, "菜单内容过多，请分成几套再导出")
            else ensure(length <= MAX_PHOTO_BYTES, "单张照片签面不能超过 2 MiB")
            total += length
            ensure(total <= MAX_UNPACKED_BYTES, "菜单和照片签面合计不能超过 24 MiB")
        }
    }

    private fun validate(menu: MealMenu) {
        val utf8 = Charsets.UTF_8.newEncoder()
        fun name(value: String, limit: Int = 1024) {
            ensure(value.length <= limit, "菜单里有过长的名称")
            // 确认后还要写入 SharedPreferences 的 XML，不能留下无效字符或孤立的代理项。
            ensure(value.hasVisibleName() && value == value.singleLineName().trim() &&
                utf8.canEncode(value) && '\uFFFE' !in value && '\uFFFF' !in value, "菜单里有无法显示的名称")
        }
        name(menu.id, 128)
        name(menu.name, MENU_FILE_NAME_LIMIT)
        ensure(menu.categories.size <= MAX_CATEGORIES && menu.presets.size <= 128 && menu.dishes.size <= MAX_DISHES,
            "每套菜单最多可传 512 道菜、128 个分类和 128 套搭配")
        val categories = mutableSetOf<String>()
        val labels = mutableSetOf<String>()
        for (category in menu.categories) {
            name(category.id, 128)
            name(category.name)
            ensure(categories.add(category.id) && labels.add(category.name), "菜单里有重复的分类")
            ensure((category.id == UNGROUPED) == (category.name == UNGROUPED), "未分类的设置有误")
        }
        val ids = mutableSetOf<String>()
        for (dish in menu.dishes) {
            name(dish.id, 128)
            name(dish.name)
            ensure(ids.add(dish.id), "菜单里有重复的菜品编号")
            ensure(categories.containsAll(dish.groups), "菜品用到了不存在的分类")
            for (tags in listOf(dish.flavors, dish.methods, dish.ingredients)) {
                ensure(tags.size <= 16, "单道菜的标签过多")
                tags.forEach { name(it, 128) }
            }
            ensure(dish.foodId == LegacyFoods.foodId(dish.model), "旧版菜单文件无法保存这道菜的餐品引用")
            val food = foods[dish.id]
            if (dish.model != null || food != null) {
                ensure(food != null && dish.model == food.key && dish.name == food.title && dish.photo == null,
                    "菜单里的预置菜与旧版菜品库不符")
            }
        }
        val plans = mutableSetOf<String>()
        for (plan in menu.presets) {
            name(plan.name)
            ensure(plans.add(plan.name), "菜单里有重名的搭配")
            ensure(categories.containsAll(plan.counts.keys), "搭配用到了不存在的分类")
            ensure(plan.counts.values.all { it > 0 }, "搭配里的分类份数应大于零")
            ensure(plan.counts.values.sumOf { it.toLong() } <= MAX_PORTIONS,
                "每套搭配最多可传 512 份")
        }
        ensure(menu.selected == null || menu.selected in plans, "找不到菜单的默认搭配")
    }

    fun write(output: OutputStream, menu: MealMenu, catalog: List<Food>, photo: (String) -> ByteArray) {
        validate(menu)
        val names = linkedMapOf<String, String>()
        val portable = menu.copy(id = "menu", dishes = menu.dishes.mapIndexed { index, dish ->
            dish.copy(
                id = dish.model ?: "hand-$index",
                photo = dish.photo?.let { names.getOrPut(it) { photoKey(names.size + 1) } },
            )
        })
        val manifest = JSONObject().put("format", FORMAT).put("version", VERSION)
            .put("menu", MenuCodec.menu(portable, legacyZip = true))
        ZipOutputStream(output).use { zip ->
            val budget = Budget()
            fun entry(name: String, bytes: ByteArray) {
                budget.add(name, bytes.size.toLong())
                zip.putNextEntry(ZipEntry(name))
                zip.write(bytes)
                zip.closeEntry()
            }
            entry(MANIFEST, manifest.toString().encodeToByteArray())
            names.forEach { (local, key) -> entry(key, photo(local)) }
        }
    }

    // Android 的 JSONObject 会覆盖重复键、宽松转换数值，且在得到对象之前就会递归。
    // v1 只用对象、数组、字符串和非负整数。在进入本地编解码器前限制深度和节点数。
    private class Manifest(bytes: ByteArray) {
        private val text = bytes.decodeToString(throwOnInvalidSequence = true)
        private var pos = 0
        private var nodes = 0

        private fun space() {
            while (pos < text.length && text[pos] in " \t\r\n") pos++
        }

        private fun take(c: Char): Boolean {
            space()
            if (text.getOrNull(pos) != c) return false
            pos++
            return true
        }

        private fun string(): String {
            ensure(take('"'))
            val start = pos
            var escaped = false
            while (true) {
                val c = text[pos++]
                ensure(c >= ' ')
                if (c == '"') {
                    if (!escaped) return text.substring(start, pos - 1)
                    return JSONTokener(text.substring(start - 1, pos)).nextValue() as String
                }
                if (c == '\\') {
                    escaped = true
                    val escape = text[pos++]
                    ensure(escape in "\"\\/bfnrtu")
                    if (escape == 'u') repeat(4) { ensure(text[pos++] in "0123456789abcdefABCDEF") }
                }
            }
        }

        private fun value(depth: Int): Any {
            ensure(depth <= 5 && ++nodes <= 128 * 1024)
            return when {
                take('{') -> JSONObject().apply {
                    if (!take('}')) {
                        do {
                            val key = string()
                            ensure(length() < MAX_CATEGORIES && !has(key) && take(':'))
                            put(key, value(depth + 1))
                        } while (take(','))
                        ensure(take('}'))
                    }
                }
                take('[') -> JSONArray().apply {
                    if (!take(']')) {
                        do {
                            ensure(length() < MAX_DISHES)
                            put(value(depth + 1))
                        } while (take(','))
                        ensure(take(']'))
                    }
                }
                text[pos] == '"' -> string()
                else -> {
                    val start = pos
                    while (pos < text.length && text[pos] in '0'..'9') pos++
                    ensure(pos - start in 1..10 && (pos == start + 1 || text[start] != '0'))
                    text.substring(start, pos).toInt()
                }
            }
        }

        // 拒绝本地解码时会被忽略、去重或强转的字段。不要求键的顺序或转义形式一致。
        private fun same(actual: Any?, expected: Any): Boolean = when (expected) {
            is JSONObject -> actual is JSONObject && actual.length() == expected.length() &&
                expected.keys().asSequence().all { same(actual.opt(it), expected.get(it)) }
            is JSONArray -> actual is JSONArray && actual.length() == expected.length() &&
                (0 until expected.length()).all { same(actual.get(it), expected.get(it)) }
            else -> actual == expected
        }

        fun menu(): MealMenu {
            val root = value(0) as JSONObject
            space()
            ensure(pos == text.length && root.length() == 3 && root.opt("format") == FORMAT,
                "这不是食运降临的菜单文件")
            ensure(root.opt("version") == VERSION, "这个版本的菜单文件暂不支持")
            val data = root.getJSONObject("menu")
            val menu = MenuCodec.menu(data)
            ensure(same(data, MenuCodec.menu(menu, legacyZip = true)))
            return menu
        }
    }

    // v1 只写一个无注释的小型 ZIP。先核对末尾目录记录，避免截断、拼接文件，
    // 也不让超大目录先于条目数量限制进入 ZipFile。
    private fun directory(file: File): MutableMap<String, ZipEntry> {
        val length = file.length()
        ensure(length <= MAX_FILE_BYTES, "菜单文件不能超过 32 MiB")
        ensure(length >= 22)
        val end = ByteBuffer.allocate(22).order(ByteOrder.LITTLE_ENDIAN)
        RandomAccessFile(file, "r").use {
            it.seek(length - 22)
            it.readFully(end.array())
        }
        ensure(end.int == 0x06054b50 && end.int == 0) // 目录结束标记，单卷
        val count = end.short.toInt()
        ensure(count in 1..MAX_DISHES + 1 && count == end.short.toInt())
        val size = end.int
        ensure(size in 1..count * 1024 && end.int.toLong() + size + 22 == length && end.short.toInt() == 0)
        return ZipFile(file).use { zip ->
            ensure(zip.size() == count)
            val entries = zip.entries().asSequence().associateByTo(mutableMapOf()) { it.name }
            ensure(entries.size == count && MANIFEST in entries && (1 until count).all { photoKey(it) in entries })
            val budget = Budget()
            entries.forEach { (name, entry) -> budget.add(name, entry.size) }
            entries
        }
    }

    // ZipFile 检查目录但不保证条目校验和，ZipInputStream 检查本地头和 CRC 却允许缺目录。
    // 两边逐项对照，只读声明长度并再探一个字节，不按外来的路径解压到磁盘。
    private fun unpack(file: File): MutableMap<String, ByteArray> {
        val remaining = directory(file)
        val data = mutableMapOf<String, ByteArray>()
        ZipInputStream(file.inputStream().buffered()).use { zip ->
            val stream = DataInputStream(zip)
            while (true) {
                val local = zip.nextEntry ?: break
                val entry = remaining.remove(local.name) ?: throw MenuFileError("菜单文件目录有误")
                val bytes = ByteArray(entry.size.toInt())
                stream.readFully(bytes)
                ensure(stream.read() == -1 && local.size == entry.size && local.crc == entry.crc &&
                    local.compressedSize == entry.compressedSize && local.method == entry.method)
                data[entry.name] = bytes
            }
        }
        ensure(remaining.isEmpty())
        return data
    }

    fun read(file: File, catalog: List<Food>): MenuParcel = try {
        val photos = unpack(file)
        val menu = Manifest(photos.remove(MANIFEST)!!).menu()
        validate(menu)
        ensure(menu.dishes.mapNotNull { it.photo }.toSet() == photos.keys, "菜单和照片签面对不上")
        val copy = menu.copy(id = UUID.randomUUID().toString(), dishes = menu.dishes.map { dish ->
            if (dish.model == null) dish.copy(id = UUID.randomUUID().toString()) else dish
        })
        MenuParcel(copy, photos)
    } catch (e: CancellationException) {
        throw e
    } catch (e: MenuFileError) {
        throw e
    } catch (_: Exception) {
        throw MenuFileError("无法读取菜单，请选择完整的食运降临菜单文件")
    }
}
