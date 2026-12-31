package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.net.URI
import java.net.URISyntaxException

/** 分享的是作者提供的网页地址，不是可自动打开的 URI 或应用指令。 */
internal fun isMenuHomepage(value: String): Boolean = try {
    val uri = URI(value)
    uri.scheme in setOf("https", "http") && uri.host != null && uri.rawUserInfo == null &&
        uri.port in -1..65535 && value.none { it.isISOControl() || it in '\u202a'..'\u202e' || it in '\u2066'..'\u2069' }
} catch (_: URISyntaxException) {
    false
}

internal data class MenuPackHint(
    val id: String, val name: String, val version: String, val homepage: String?,
    // 仅展示路径带 ZIP 解压长度和 CRC。旧版 v2 没有这对字段。
    val entry: Pair<Long, Long>? = null,
) {
    fun json() = JSONObject().put("id", id).put("name", name).put("version", version).put("homepage", homepage).apply {
        entry?.let { (size, crc) ->
            put("size", size.toInt())
            // CRC 用满 32 位，沿用旧文件的八位十六进制文本。
            put("crc", crc.toString(16).padStart(8, '0'))
        }
    }

    companion object {
        private val zipCrc = Regex("[0-9a-f]{8}")

        fun read(o: JSONObject, appearance: Boolean = false): MenuPackHint {
            val id = o.getString("id")
            require(PackSchema.packageId.matches(id))
            val version = o.getString("version")
            PackSchema.parts(version)
            val url = if (o.has("homepage")) PackSchema.label(o.get("homepage"), "homepage") else null
            require(url == null || isMenuHomepage(url))
            val entry = if (o.has("size") || o.has("crc")) {
                require(appearance)
                val size = o.get("size")
                val crc = o.get("crc")
                require(size is Int && size in 1..PackArchive.MAX_BYTES && crc is String && zipCrc.matches(crc))
                size.toLong() to crc.toLong(16)
            } else null
            return MenuPackHint(id, PackSchema.label(o.get("name"), "name"), version, url, entry)
        }
    }
}

/** 预设来源和外观不同时才另记一份；换外观后不能沿用上一张签面的资源路径。 */
internal data class MenuPresetHint(val foodId: String, val source: MenuPackHint?)

/** 只描述这一道菜。这里的标签是资源包快照，不代替菜单里实际选中的标签。 */
internal data class MenuReference(
    val source: MenuPackHint? = null,
    val appearance: Map<String, MenuPackHint> = emptyMap(),
    val tags: List<PackTagSnapshot> = emptyList(),
    val preset: MenuPresetHint? = null,
) {
    fun json() = JSONObject().apply {
        put("source", source?.json())
        put("appearance", JSONObject().apply { appearance.forEach { (path, pack) -> put(path, pack.json()) } })
        put("tags", JSONArray(tags.map { tag ->
            JSONObject().put("id", tag.id).put("name", tag.name)
                .put("facet", tag.facet).put("facetName", tag.facetName)
        }))
        preset?.let { put("preset", JSONObject().put("foodId", it.foodId).put("source", it.source?.json())) }
    }

    companion object {
        private val texture = Regex("""textures/${PackSchema.SEG}\.png""")
        fun read(o: JSONObject): MenuReference {
            val source = o.optJSONObject("source")?.let(MenuPackHint::read)
            val files = o.getJSONObject("appearance")
            val appearance = files.keys().asSequence().associateWith { path ->
                require(path == "model.tray" || path == "lettering.png" || path == "preview.webp" ||
                    texture.matches(path) && files.has("model.tray"))
                MenuPackHint.read(files.getJSONObject(path), appearance = true)
            }
            require("model.tray" !in appearance || "preview.webp" !in appearance)
            val raw = o.getJSONArray("tags")
            val ids = mutableSetOf<String>()
            val tags = List(raw.length()) { index ->
                val tag = raw.getJSONObject(index)
                val id = tag.getString("id")
                val facet = tag.getString("facet")
                require(PackSchema.tag.matches(id) && ids.add(id) && PackSchema.facet.matches(facet))
                PackTagSnapshot(id, PackSchema.label(tag.get("name"), "name"),
                    facet, PackSchema.label(tag.get("facetName"), "facetName"))
            }
            val preset = o.optJSONObject("preset")?.let {
                val id = it.getString("foodId")
                require(PackSchema.food.matches(id))
                MenuPresetHint(id, it.optJSONObject("source")?.let(MenuPackHint::read))
            }
            return MenuReference(source, appearance, tags, preset)
        }
    }
}

private fun PackManifest.hint(entry: Pair<Long, Long>? = null) =
    MenuPackHint(id, name, version, homepage?.takeIf(::isMenuHomepage), entry)

/** 不枚举安装清单。模型生效时图片签只是备用；不匹配的贴图已由 origins 跳过。 */
internal fun PackLibrary.currentReference(id: String, title: String): MenuReference {
    val files = origins(id)
    val dir = foodDirectory(id)
    val appearance = buildMap {
        for ((path, pack) in files) {
            val key = path.removePrefix(dir)
            if (key == "food.json" || key == "preview.webp" && dir + "model.tray" in files) continue
            if (key == "lettering.png" && !matchesLettering(id, title, pack)) continue
            put(key, pack.manifest.hint(pack.entryInfo(path)))
        }
    }
    return MenuReference(source(id)?.manifest?.hint(), appearance, labels.tagsFor(id))
}

/** 只带走仍在用的预设来源，供换外观时调用（含原来与外观共用来源的情况）。 */
internal fun MenuDish.presetReference(): MenuReference? {
    val id = adoption?.source ?: return null
    val hint = reference?.preset?.takeIf { it.foodId == id }
        ?: MenuPresetHint(id, reference?.source.takeIf { id == foodId })
    return MenuReference(preset = hint)
}

/** 选中、应用资源与导出时分别刷新外观和预设。缺定义时各自沿用最后一份。 */
internal fun MenuDish.rememberSource(library: PackLibrary): MenuDish {
    val sourceId = adoption?.source
    val previous = reference?.preset?.takeIf { it.foodId == sourceId }
    val look = when {
        foodId == null -> null
        library.defines(foodId) -> library.currentReference(foodId, name)
        previous != null && foodId == sourceId && reference.source == null ->
            reference.copy(source = previous.source)
        else -> reference
    }
    val preset = sourceId?.takeUnless { it == foodId }?.let {
        MenuPresetHint(it, library.source(it)?.manifest?.hint() ?: previous?.source)
    }
    val next = if (preset != null) (look ?: MenuReference()).copy(preset = preset) else look?.copy(preset = null)
    val rows = variants.map { row ->
        val face = row.appearance
        if (face?.foodId == null || !library.defines(face.foodId)) row
        else row.copy(appearance = face.copy(reference = library.currentReference(face.foodId, name)))
    }
    return if (next == reference && rows == variants) this else copy(reference = next, variants = rows)
}

internal data class MissingFood(
    val dish: MenuDish, val foodId: String, val pack: MenuPackHint?, val variant: String? = null,
) {
    val title get() = if (variant == null) dish.name else "${dish.name} · $variant"
}

internal data class MissingFoods(val pack: MenuPackHint?, val items: List<MissingFood>) {
    val dishes = items.map { it.dish }.distinctBy { it.id }
}

internal data class MenuAvailability(
    val missing: List<MissingFoods>, val differentCount: Int, val art: List<MenuPackHint>,
    val missingPresets: List<MissingFoods> = emptyList(),
) {
    // 同一道菜的多种规格可能分别来自不同的包。
    val missingCount = missing.flatMap { it.dishes }.distinctBy { it.id }.size
    val missingPresetCount = missingPresets.sumOf { it.dishes.size }
    val ready get() = missingCount == 0 && missingPresetCount == 0 && differentCount == 0
}

private fun List<MissingFood>.byPack() =
    groupBy { it.pack?.id }.values.map { MissingFoods(it.first().pack, it) }

/** 预览只查启用快照。不要求推荐来源存在；同 ID 由其他包提供也能直接用。 */
internal fun MealMenu.availability(library: PackLibrary): MenuAvailability {
    val absent = mutableListOf<MissingFood>()
    val presets = mutableListOf<MissingFood>()
    val art = linkedMapOf<String, MenuPackHint>()
    val different = mutableSetOf<String>()
    fun check(dish: MenuDish, id: String, reference: MenuReference?, variant: String? = null) {
        if (!library.defines(id)) {
            absent.add(MissingFood(dish, id, reference?.source, variant))
            return
        }
        val expected = reference?.appearance ?: return
        // 预设更新需要本人确认，预览以发来的实际菜名核对题字。
        val actual = library.currentReference(id, dish.name).appearance
        val changed = expected.filter { (key, hint) ->
            val from = actual[key]
            from == null || from.id != hint.id || from.version != hint.version ||
                hint.entry != null && hint.entry != from.entry
        }
        if (changed.isNotEmpty() || actual.keys != expected.keys) different.add(dish.id)
        for (hint in changed.values) art.putIfAbsent(hint.id, hint)
    }
    for (dish in dishes) {
        val preset = dish.adoption?.source
        if (preset != null && preset != dish.foodId && !library.defines(preset)) {
            presets.add(MissingFood(dish, preset, dish.reference?.preset?.source))
        }
        dish.foodId?.let { check(dish, it, dish.reference) }
        if (dish.variants.none { it.appearance?.foodId != null }) continue
        for (option in optionsFor(dish)) {
            val face = option.variant?.appearance ?: continue
            face.foodId?.let { check(dish, it, face.reference, option.label) }
        }
    }
    return MenuAvailability(absent.byPack(), different.size, art.values.toList(), presets.byPack())
}
