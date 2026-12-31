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

    private val MenuDish.needsReference get() = foodId != null || adoption?.source != null
    private val MealMenu.requiresV4 get() = presets.any { it.budgetFen != null } ||
        dishes.any { it.priceFen != null || it.variants.isNotEmpty() || it.defaultVariantId != null }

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

    private fun validateLabels(menu: MealMenu, name: (String, Int) -> Unit) {
        ensure(menu.facets.size <= 128, "每套菜单最多可传 128 个标签组")
        val groups = mutableSetOf<String>()
        for (group in menu.facets) {
            name(group.id, 128)
            name(group.name, 1024)
            ensure(group.id != "name" && groups.add(group.id), "菜单里的标签组编号无效或重复")
        }
        // 固定分栏和菜单类别也是标签，不能让外来的组抢占它们的 ID。
        val owners = mutableMapOf<String, DishFacet>()
        for (group in menu.tagFacets()) for ((id, label) in group.tags) {
            name(id, 128)
            name(label, 1024)
            ensure(owners.put(id, group) == null, "菜单里的标签编号重复")
        }
        // 即使用户已删掉某个内置值，旧菜的中文分栏仍会按固定 ID 解读。
        for (axis in PickerAxis.entries) for (id in axis.legacy.keys) {
            val owner = owners[id] ?: continue
            ensure(owner.id == axis.id, "内置标签与所属分栏不符")
        }
        ensure(menu.singleChoiceConflict() == null, "单选标签组只能选一个标签")
        for (dish in menu.dishes) {
            ensure(dish.tagIds.none { owners[it]?.id == PickerAxis.GROUP.id }, "不能用额外标签代替分类")
            ensure(owners.keys.containsAll(menu.tagsOf(dish)), "菜品用到了不存在的标签")
            val adoption = dish.adoption ?: continue
            ensure(adoption.source != null || adoption.baseline.isEmpty(), "预设来源缺失")
            adoption.source?.let { ensure(PackSchema.food.matches(it), "菜单中的预设来源无效") }
            // 历史基准可能来自已停用的包或已删的组；不要求这些旧值还在现有菜单中。
            adoption.personal.forEach { name(it, 128) }
            for ((field, values) in adoption.baseline) {
                name(field, 128)
                ensure(field != "name" || values.size == 1, "预设中的菜名无效")
                val limit = if (field == "name" || field == PickerAxis.GROUP.id) 1024 else 128
                values.forEach { name(it, limit) }
            }
        }
        ensure(menu.forSharing() == menu, "菜单中有未使用或不一致的标签定义")
    }

    private fun validate(menu: MealMenu, version: Int) {
        val utf8 = Charsets.UTF_8.newEncoder()
        fun name(value: String, limit: Int = 1024) {
            ensure(value.length <= limit, "菜单里有过长的名称")
            // 确认后还要写入 SharedPreferences 的 XML，不能留下无效字符或孤立的代理项。
            ensure(value.hasVisibleName() && value == value.singleLineName().trim() &&
                utf8.canEncode(value) && '\uFFFE' !in value && '\uFFFF' !in value, "菜单里有无法显示的名称")
        }
        name(menu.id, 128)
        name(menu.name, MENU_FILE_NAME_LIMIT)
        ensure(version >= 4 || !menu.requiresV4, "旧版菜单不支持规格、价格或预算")
        ensure(version >= 3 || !menu.hasSharedFields, "旧版菜单不支持标签组、条件搭配或独立预设")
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
        if (version >= 3) validateLabels(menu, ::name)
        val ids = mutableSetOf<String>()
        val selected = mutableSetOf<String>()
        for (dish in menu.dishes) {
            name(dish.id, 128)
            name(dish.name)
            ensure(ids.add(dish.id), "菜单里有重复的菜品编号")
            ensure(categories.containsAll(dish.groups), "菜品用到了不存在的分类")
            if (version >= 4) {
                menu.variantError(dish)?.let { throw MenuFileError("「${dish.name}」：$it") }
                ensure((dish.priceFen ?: 0L) >= 0, "每份价格不能为负数")
                for (variant in dish.variants) {
                    name(variant.id, 128)
                    ensure((variant.priceFen ?: 0L) >= 0, "规格价格不能为负数")
                    val face = variant.appearance ?: continue
                    if (face.foodId != null) ensure(PackSchema.food.matches(face.foodId), "规格的餐品 ID 无效")
                    ensure(face.reference == null || face.foodId != null && face.reference.preset == null,
                        "规格的外观来源无效")
                }
            }
            for (tags in listOf(dish.flavors, dish.methods, dish.ingredients)) {
                ensure(tags.size <= 16, "单道菜的标签过多")
                tags.forEach { name(it, 128) }
            }
            if (version != 1) {
                val id = dish.foodId
                if (id != null) {
                    ensure(PackSchema.food.matches(id) && (version >= 3 || selected.add(id)),
                        "菜单里的餐品 ID 无效或重复")
                    ensure(dish.photo == null, "一道菜只能选一种签面")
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
            plan.counts.keys.forEach { name(it, 128) }
            ensure((plan.budgetFen ?: 0L) >= 0, "整餐预算不能为负数")
            if (version >= 3) ensure(menu.supports(plan), "搭配引用的分类或标签不可用")
            else ensure(categories.containsAll(plan.counts.keys), "搭配用到了不存在的分类")
            ensure(plan.counts.values.all { it > 0 }, "搭配里的分类份数应大于零")
            ensure(plan.counts.values.sumOf { it.toLong() } <= MAX_PORTIONS,
                "每套搭配最多可传 512 份")
        }
        ensure(menu.selected == null || menu.selected in plans, "找不到菜单的默认搭配")
    }

    // 旧入口仍只生产 v1，不能悄悄舍弃第三方引用；手机按实际用到的能力选择格式。
    fun write(output: OutputStream, menu: MealMenu, catalog: List<Food>, photo: (String) -> ByteArray) =
        writeArchive(output, menu, null, photo)

    fun write(output: OutputStream, menu: MealMenu, library: PackLibrary, photo: (String) -> ByteArray) =
        write(output, menu, library, includePrices = false, photo = photo)

    fun write(output: OutputStream, menu: MealMenu, library: PackLibrary,
              includePrices: Boolean, photo: (String) -> ByteArray) {
        val selected = if (includePrices) menu else menu.withoutPrices()
        writeArchive(output, selected.forSharing(), library, photo)
    }

    private fun referenceJson(
        reference: MenuReference, dish: MenuDish, version: Int, variant: DishVariant? = null,
    ) = reference.json().apply {
        put("foodId", if (variant == null) dish.foodId else variant.appearance?.foodId)
        // 同一餐品可以同时借给几道菜、几种规格，题字与来源提示仍须逐行核对。
        if (version >= 3) put("item", dish.id)
        if (variant != null) put("variant", variant.id)
    }

    private fun variantKey(item: String, index: Int) = "$item-v${index + 1}"

    /** 进出文件均重排身份。默认规格用旧行 ID 定位，不把顺序当成用户的选择。 */
    private fun MenuDish.renumber(item: String, key: (Int) -> String): MenuDish {
        val rows = variants.mapIndexed { index, row -> row.copy(id = key(index)) }
        val chosen = defaultVariantId?.let { id -> rows[variants.indexOfFirst { it.id == id }].id }
        return copy(id = item, variants = rows, defaultVariantId = chosen)
    }

    private fun menuJson(menu: MealMenu, version: Int): JSONObject {
        val data = MenuCodec.menu(menu, legacyZip = version == 1)
        if (version < 3) {
            val plans = data.getJSONArray("plans")
            for (i in 0 until plans.length()) plans.getJSONObject(i).remove("order")
        }
        return data
    }

    private fun writeArchive(output: OutputStream, menu: MealMenu, library: PackLibrary?, photo: (String) -> ByteArray) {
        val legacy = library == null
        val ids = menu.dishes.mapNotNull { it.foodId }
        val version = when {
            legacy -> 1
            menu.requiresV4 -> 4
            menu.hasSharedFields -> 3
            ids.toSet().size != ids.size || menu.presets.any { it.counts.size > 1 } -> 3
            else -> 2
        }
        validate(menu, version)
        val names = linkedMapOf<String, String>()
        val references = JSONArray()
        val portable = menu.copy(id = "menu", dishes = menu.dishes.mapIndexed { index, dish ->
            val id = if (legacy) dish.model ?: "hand-$index" else "item-${index + 1}"
            val source = if (library == null) dish else dish.rememberSource(library)
            val item = source.renumber(id) { variantKey(id, it) }
                .mapSharedPhotos { names.getOrPut(it) { photoKey(names.size + 1) } }
            if (!legacy && item.needsReference) {
                references.put(referenceJson(item.reference ?: MenuReference(), item, version))
            }
            item.copy(reference = null, variants = item.variants.map { row ->
                val face = row.appearance
                if (face?.foodId == null) row else {
                    references.put(referenceJson(face.reference ?: MenuReference(), item, version, row))
                    row.copy(appearance = face.copy(reference = null))
                }
            })
        })
        ensure(names.size <= MAX_DISHES, "每套菜单最多可传 512 张照片签面")
        val manifest = JSONObject().put("format", FORMAT).put("version", version)
            .put("menu", menuJson(portable, version))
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
        private val root = ArchiveJson(bytes, MAX_CATEGORIES, MAX_DISHES, setOf("priceFen", "budgetFen")).read()
        private val version = root.opt("version") as? Int
        val legacy = version == 1

        // 拒绝本地解码时会被忽略、去重或强转的字段。不要求键的顺序或转义形式一致。
        private fun same(actual: Any?, expected: Any): Boolean = when (expected) {
            is JSONObject -> actual is JSONObject && actual.length() == expected.length() &&
                expected.keys().asSequence().all { same(actual.opt(it), expected.get(it)) }
            is JSONArray -> actual is JSONArray && actual.length() == expected.length() &&
                (0 until expected.length()).all { same(actual.get(it), expected.get(it)) }
            // 金额按 Long 存储；小整数在 ArchiveJson 中仍是 Int，不能误拒绝 0 元。
            is Long -> actual == expected || actual is Int && actual.toLong() == expected
            else -> actual == expected
        }

        fun menu(): MealMenu {
            ensure(root.opt("format") == FORMAT, "请从菜单管理选择食运降临导出的菜单 ZIP")
            if (version == null || version !in 1..4) throw MenuFileError("菜单文件版本暂不支持，请升级食运降临后再试")
            ensure(root.length() == if (legacy) 3 else 4)
            val data = root.getJSONObject("menu")
            val menu = MenuCodec.menu(data)
            ensure(same(data, menuJson(menu, version)))
            validate(menu, version)
            if (legacy) return menu
            ensure(menu.id == "menu")
            val rows = data.getJSONArray("dishes")
            val references = root.getJSONArray("references")
            val mismatch = "菜单中的餐品引用和已选菜品不一致"
            var index = 0
            fun readReference(dish: MenuDish, variant: DishVariant? = null): MenuReference {
                ensure(index < references.length(), mismatch)
                val raw = references.getJSONObject(index++)
                val reference = MenuReference.read(raw)
                ensure(same(raw, referenceJson(reference, dish, version, variant)), mismatch)
                if (variant != null) ensure(reference.preset == null, mismatch)
                else {
                    ensure(reference.preset?.foodId == dish.adoption?.source?.takeUnless { it == dish.foodId }, mismatch)
                    if (dish.foodId == null) ensure(reference.source == null && reference.appearance.isEmpty() &&
                        reference.tags.isEmpty(), mismatch)
                }
                return reference
            }
            val dishes = menu.dishes.mapIndexed { i, dish ->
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
                val hint = if (dish.needsReference) readReference(dish) else null
                dish.copy(reference = hint, variants = dish.variants.mapIndexed { j, variant ->
                    val face = variant.appearance
                    ensure(variant.id == variantKey(dish.id, j) && face?.reference == null, mismatch)
                    if (face?.foodId == null) variant else
                        variant.copy(appearance = face.copy(reference = readReference(dish, variant)))
                })
            }
            ensure(index == references.length(), mismatch)
            return menu.copy(dishes = dishes)
        }
    }

    // 各版都只写一个无注释的小型 ZIP。先核对末尾目录记录，避免截断、拼接文件，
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
        ensure(menu.sharedPhotoNames == photos.keys, "菜单和照片签面对不上")
        val copy = menu.copy(id = UUID.randomUUID().toString(), dishes = menu.dishes.map { dish ->
            if (manifest.legacy && dish.model != null) dish
            else dish.renumber(UUID.randomUUID().toString()) { UUID.randomUUID().toString() }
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
