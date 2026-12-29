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
            // ArchiveJson 的整数范围是非负 Int，ZIP CRC 则用满 32 位。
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

/** 只描述这一道菜。标签是分享当时的快照，不会向本机注册分栏、标签或餐品。 */
internal data class MenuReference(
    val source: MenuPackHint? = null,
    val appearance: Map<String, MenuPackHint> = emptyMap(),
    val tags: List<PackTagSnapshot> = emptyList(),
) {
    fun json() = JSONObject().apply {
        put("source", source?.json())
        put("appearance", JSONObject().apply { appearance.forEach { (path, pack) -> put(path, pack.json()) } })
        put("tags", JSONArray(tags.map { tag ->
            JSONObject().put("id", tag.id).put("name", tag.name)
                .put("facet", tag.facet).put("facetName", tag.facetName)
        }))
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
            return MenuReference(source, appearance, tags)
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

/** 选中、应用资源与导出时都按当前生效的组合取一次。缺定义时沿用菜单的最后一份。 */
internal fun MenuDish.rememberSource(library: PackLibrary): MenuDish {
    val id = foodId ?: return this
    if (!library.defines(id)) return this
    return copy(reference = library.currentReference(id, name))
}

internal data class MissingFoods(val pack: MenuPackHint?, val dishes: List<MenuDish>)

internal data class MenuAvailability(
    val missing: List<MissingFoods>, val differentCount: Int, val art: List<MenuPackHint>,
) {
    val missingCount = missing.sumOf { it.dishes.size }
    val ready get() = missingCount == 0 && differentCount == 0
}

/** 预览只查启用快照。不要求推荐来源存在；同 ID 由其他包提供也能直接用。 */
internal fun MealMenu.availability(library: PackLibrary): MenuAvailability {
    val absent = mutableListOf<MenuDish>()
    val art = linkedMapOf<String, MenuPackHint>()
    var different = 0
    for (dish in dishes) {
        val id = dish.foodId ?: continue
        if (!library.defines(id)) {
            absent.add(dish)
            continue
        }
        val expected = dish.reference?.appearance ?: continue
        // 题字取决于导入后实际用的菜名。只让临时副本跟随本机资源，保留发来的快照。
        val actual = checkNotNull(dish.followPacks(library).reference).appearance
        val changed = expected.filter { (key, hint) ->
            val from = actual[key]
            from == null || from.id != hint.id || from.version != hint.version ||
                hint.entry != null && hint.entry != from.entry
        }
        if (changed.isNotEmpty() || actual.keys != expected.keys) different++
        for (hint in changed.values) art.putIfAbsent(hint.id, hint)
    }
    val missing = absent.groupBy { it.reference?.source?.id }.values.map {
        MissingFoods(it.first().reference?.source, it)
    }
    return MenuAvailability(missing, different, art.values.toList())
}
