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

internal data class MenuPackHint(val id: String, val name: String, val version: String, val homepage: String?) {
    fun json() = JSONObject().put("id", id).put("name", name).put("version", version).put("homepage", homepage)

    companion object {
        fun read(o: JSONObject): MenuPackHint {
            val id = o.getString("id")
            require(PackSchema.packageId.matches(id))
            val version = o.getString("version")
            PackSchema.parts(version)
            val url = if (o.has("homepage")) PackSchema.label(o.get("homepage"), "homepage") else null
            require(url == null || isMenuHomepage(url))
            return MenuPackHint(id, PackSchema.label(o.get("name"), "name"), version, url)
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
                MenuPackHint.read(files.getJSONObject(path))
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

private fun PackManifest.hint() = MenuPackHint(id, name, version, homepage?.takeIf(::isMenuHomepage))

/** 不枚举安装清单。模型生效时图片签只是备用；不匹配的贴图已由 origins 跳过。 */
internal fun PackLibrary.currentReference(id: String): MenuReference {
    val files = origins(id)
    val dir = foodDirectory(id)
    val appearance = buildMap {
        for ((path, pack) in files) {
            val key = path.removePrefix(dir)
            if (key == "food.json" || key == "preview.webp" && dir + "model.tray" in files) continue
            put(key, pack.manifest.hint())
        }
    }
    return MenuReference(source(id)?.manifest?.hint(), appearance, labels.tagsFor(id))
}

/** 选中时存一份，导出时再按当下生效的组合取一次。缺定义时沿用菜单的最后一份。 */
internal fun MenuDish.rememberSource(library: PackLibrary): MenuDish {
    val id = foodId ?: return this
    if (!library.defines(id)) return this
    return copy(reference = library.currentReference(id))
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
        val actual = library.currentReference(id).appearance
        val changed = expected.filter { (key, hint) ->
            val from = actual[key]
            from == null || from.id != hint.id || from.version != hint.version
        }
        if (changed.isNotEmpty() || actual.keys != expected.keys) different++
        for (hint in changed.values) art.putIfAbsent(hint.id, hint)
    }
    val missing = absent.groupBy { it.reference?.source?.id }.values.map {
        MissingFoods(it.first().reference?.source, it)
    }
    return MenuAvailability(missing, different, art.values.toList())
}
