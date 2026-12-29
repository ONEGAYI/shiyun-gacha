package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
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
    // v1 的编号、模型和名称只能按当年的 21 项校验，不能按当前启用的资源猜测。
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

    private fun validate(menu: MealMenu, legacy: Boolean) {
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
        val selected = mutableSetOf<String>()
        for (dish in menu.dishes) {
            name(dish.id, 128)
            name(dish.name)
            ensure(ids.add(dish.id), "菜单里有重复的菜品编号")
            ensure(categories.containsAll(dish.groups), "菜品用到了不存在的分类")
            for (tags in listOf(dish.flavors, dish.methods, dish.ingredients)) {
                ensure(tags.size <= 16, "单道菜的标签过多")
                tags.forEach { name(it, 128) }
            }
            if (!legacy) {
                val id = dish.foodId
                if (id != null) {
                    ensure(PackSchema.food.matches(id) && selected.add(id), "菜单里的餐品 ID 无效或重复")
                    ensure(dish.photo == null, "照片签面只能用于手写菜")
                }
                if (dish.model != null) ensure(id != null && id == LegacyFoods.foodId(dish.model),
                    "菜单里的旧模型键与餐品 ID 不符")
                continue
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

    // 旧入口仍只生产 v1，不能悄悄舍弃第三方引用；手机传入生效的资源快照，固定生产 v2。
    fun write(output: OutputStream, menu: MealMenu, catalog: List<Food>, photo: (String) -> ByteArray) =
        writeArchive(output, menu, null, photo)

    fun write(output: OutputStream, menu: MealMenu, library: PackLibrary, photo: (String) -> ByteArray) =
        writeArchive(output, menu, library, photo)

    private fun writeArchive(output: OutputStream, menu: MealMenu, library: PackLibrary?, photo: (String) -> ByteArray) {
        val legacy = library == null
        validate(menu, legacy)
        val names = linkedMapOf<String, String>()
        val references = JSONArray()
        val portable = menu.copy(id = "menu", dishes = menu.dishes.mapIndexed { index, dish ->
            if (library != null && dish.foodId != null) {
                val reference = dish.rememberSource(library).reference ?: MenuReference()
                references.put(reference.json().put("foodId", dish.foodId))
            }
            dish.copy(
                id = if (legacy) dish.model ?: "hand-$index" else "item-${index + 1}",
                reference = null,
                photo = dish.photo?.let { names.getOrPut(it) { photoKey(names.size + 1) } },
            )
        })
        val manifest = JSONObject().put("format", FORMAT).put("version", if (legacy) 1 else 2)
            .put("menu", MenuCodec.menu(portable, legacyZip = legacy))
        if (!legacy) manifest.put("references", references)
        ZipOutputStream(output).use { zip ->
            val budget = Budget()
            fun entry(name: String, bytes: ByteArray) {
                budget.add(name, bytes.size.toLong())
                if (!legacy && name == MANIFEST) {
                    // 跨包汇集的标签也须符合读端的节点与数组上限，不能写出另一台手机打不开的文件。
                    try {
                        Manifest(bytes).menu()
                    } catch (_: IllegalArgumentException) {
                        throw MenuFileError("菜单来源或标签过多，请分成几套再导出")
                    }
                }
                zip.putNextEntry(ZipEntry(name))
                zip.write(bytes)
                zip.closeEntry()
            }
            entry(MANIFEST, manifest.toString().encodeToByteArray())
            names.forEach { (local, key) -> entry(key, photo(local)) }
        }
    }

    private class Manifest(bytes: ByteArray) {
        private val root = ArchiveJson(bytes, MAX_CATEGORIES, MAX_DISHES).read()
        val legacy = root.opt("version") == 1

        // 拒绝本地解码时会被忽略、去重或强转的字段。不要求键的顺序或转义形式一致。
        private fun same(actual: Any?, expected: Any): Boolean = when (expected) {
            is JSONObject -> actual is JSONObject && actual.length() == expected.length() &&
                expected.keys().asSequence().all { same(actual.opt(it), expected.get(it)) }
            is JSONArray -> actual is JSONArray && actual.length() == expected.length() &&
                (0 until expected.length()).all { same(actual.get(it), expected.get(it)) }
            else -> actual == expected
        }

        fun menu(): MealMenu {
            ensure(root.opt("format") == FORMAT, "请从菜单管理选择食运降临导出的菜单 ZIP")
            ensure(legacy || root.opt("version") == 2, "菜单文件版本暂不支持，请升级食运降临后再试")
            ensure(root.length() == if (legacy) 3 else 4)
            val data = root.getJSONObject("menu")
            val menu = MenuCodec.menu(data)
            ensure(same(data, MenuCodec.menu(menu, legacyZip = legacy)))
            validate(menu, legacy)
            if (legacy) return menu
            ensure(menu.id == "menu")
            val rows = data.getJSONArray("dishes")
            val references = root.getJSONArray("references")
            val mismatch = "菜单中的餐品引用和已选菜品不一致"
            ensure(references.length() == menu.dishes.count { it.foodId != null }, mismatch)
            var index = 0
            return menu.copy(dishes = menu.dishes.mapIndexed { i, dish ->
                val row = rows.getJSONObject(i)
                ensure(dish.id == "item-${i + 1}" && !row.has("reference"))
                val id = dish.foodId
                if (row.has("packCategories")) {
                    ensure(id != null)
                    val suggestions = row.getJSONArray("packCategories")
                    for (j in 0 until suggestions.length()) PackSchema.label(suggestions.get(j), "packCategories")
                }
                if (row.has("packName")) {
                    ensure(row.has("packCategories") && PackSchema.label(row.get("packName"), "packName") == dish.name)
                }
                if (id == null) return@mapIndexed dish
                val raw = references.getJSONObject(index++)
                val reference = MenuReference.read(raw)
                ensure(same(raw, reference.json().put("foodId", id)), mismatch)
                dish.copy(reference = reference)
            })
        }
    }

    // 两版都只写一个无注释的小型 ZIP。先核对末尾目录记录，避免截断、拼接文件，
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
            ensure("manifest.json" !in entries, "这是资源包，请到「设置 → 资源包」导入。菜单 ZIP 应包含 menu.json。")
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
        val manifest = Manifest(photos.remove(MANIFEST)!!)
        val menu = manifest.menu()
        ensure(menu.dishes.mapNotNull { it.photo }.toSet() == photos.keys, "菜单和照片签面对不上")
        val copy = menu.copy(id = UUID.randomUUID().toString(), dishes = menu.dishes.map { dish ->
            if (manifest.legacy && dish.model != null) dish else dish.copy(id = UUID.randomUUID().toString())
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
