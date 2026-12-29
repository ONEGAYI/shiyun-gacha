package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.io.IOException

internal class PackError(message: String) : IOException(message)

internal data class PackManifest(
    val id: String, val name: String, val version: String, val authors: List<String>,
    val description: String?, val license: String?, val homepage: String?,
    val minEngineVersion: String?, val dependencies: Map<String, String>,
    val textureLayouts: Map<String, String> = emptyMap(),
)

internal data class PackFood(
    val id: String, val name: String,
    val aliases: List<String>, val categories: List<String>, val tags: List<String>,
    val description: String?,
) {
    val directory get() = foodDirectory(id)
}

internal object PackSchema {
    const val SEG = "[a-z0-9_-]{1,60}"
    private val packageId = Regex("@$SEG/$SEG")
    private val tag = Regex("$SEG:tag/$SEG")
    private val texture = Regex("""assets/$SEG/food/$SEG/textures/$SEG\.png""")
    private val facet = Regex("$SEG:facet/$SEG")
    private val food = Regex("$SEG:food/$SEG")
    private val version = Regex("""[0-9]{1,10}(\.[0-9]{1,10}){2}""")
    private val engine = listOf(1, 0, 0)

    private fun label(value: Any?, field: String): String {
        if (value !is String || value.length > 256 || !value.hasVisibleName() ||
            value != value.singleLineName().trim() || '\uFFFE' in value || '\uFFFF' in value ||
            !Charsets.UTF_8.newEncoder().canEncode(value))
            throw PackError("$field 需要可见单行文字（最多 256 字）")
        return value
    }

    private fun JSONObject.text(key: String) = label(opt(key), key)
    private fun JSONObject.optional(key: String) = if (has(key)) text(key) else null
    private fun JSONObject.description(): String? {
        if (!has("description")) return null
        val value = opt("description")
        if (value !is String || !Charsets.UTF_8.newEncoder().canEncode(value))
            throw PackError("description 需要 UTF-8 字符串")
        return value
    }

    private fun JSONObject.strings(key: String): List<String> {
        if (!has(key)) return emptyList()
        val items = opt(key) as? JSONArray ?: throw PackError("$key 需要字符串数组")
        return List(items.length()) { label(items.opt(it), key) }
    }

    private fun JSONObject.only(vararg keys: String) {
        for (key in keys()) if (key !in keys) throw PackError("请移除未知字段 $key")
    }

    private fun parts(text: String): List<Int> {
        if (!version.matches(text)) throw PackError("请使用三段版本号，如 1.0.0")
        return text.split('.').map { it.toIntOrNull() ?: throw PackError("版本号过大") }
    }

    fun meets(actual: String, minimum: String) =
        parts(actual).zip(parts(minimum)).firstOrNull { it.first != it.second }
            ?.let { it.first > it.second } ?: true

    fun manifest(json: JSONObject, files: Set<String>): PackManifest = with(json) {
        only("format", "id", "name", "version", "authors", "description", "license", "homepage",
            "minEngineVersion", "dependencies", "textureLayouts")
        if (opt("format") != 1) throw PackError("仅支持整数 format: 1，请检查打包工具版本")
        val id = text("id")
        if (!packageId.matches(id)) throw PackError("id 请使用 @scope/package")
        val authors = strings("authors")
        if (authors.isEmpty()) throw PackError("authors 至少需要一位作者")
        val min = optional("minEngineVersion")
        if (min != null && parts(min).zip(engine).firstOrNull { (a, b) -> a != b }?.let { it.first > it.second } == true)
            throw PackError("需要资源引擎 $min，请升级应用")
        val deps = buildMap {
            if (has("dependencies")) {
                val map = optJSONObject("dependencies") ?: throw PackError("dependencies 需要包 ID 到最低版本的映射")
                for (key in map.keys()) {
                    if (!packageId.matches(key)) throw PackError("dependencies 包 ID 有误：$key")
                    put(key, map.text(key).also { parts(it) })
                }
            }
        }
        val layouts = buildMap {
            if (has("textureLayouts")) {
                val map = optJSONObject("textureLayouts") ?: throw PackError("textureLayouts 需要贴图路径到布局的映射")
                for (path in map.keys()) {
                    if (path !in files || !texture.matches(path))
                        throw PackError("textureLayouts：$path 请使用本包 textures 下 PNG 的完整路径")
                    val layout = map.opt(path)
                    if (layout !is String || layout.isEmpty() || layout != layout.trim() ||
                        layout.any { it.isISOControl() || it == '\u2028' || it == '\u2029' } ||
                        !Charsets.UTF_8.newEncoder().canEncode(layout) || layout.encodeToByteArray().size > 255)
                        throw PackError("textureLayouts：$path 需要非空单行布局（最多 255 个 UTF-8 字节）")
                    put(path, layout)
                }
            }
        }
        PackManifest(id, text("name"), text("version").also { parts(it) }, authors, description(),
            optional("license"), optional("homepage"), min, deps, layouts)
    }

    fun food(id: String, json: JSONObject): PackFood = with(json) {
        only("name", "aliases", "categories", "tags", "description")
        val tags = strings("tags")
        if (tags.any { !tag.matches(it) }) throw PackError("tags 需要完整的标签 ID")
        PackFood(id, text("name"), strings("aliases"), strings("categories"), tags, description())
    }

    fun labelFile(scope: String, kind: String, key: String, json: JSONObject): PackLabelFile = with(json) {
        when (kind) {
            "facet" -> {
                only("name")
                PackFacet("$scope:facet/$key", text("name"))
            }
            "tag" -> {
                only("name", "facet")
                val parent = text("facet")
                if (!facet.matches(parent)) throw PackError("facet 需要完整的维度 ID")
                PackTag("$scope:tag/$key", text("name"), parent)
            }
            "bindings" -> PackBindings(keys().asSequence().associateWith { id ->
                if (!tag.matches(id)) throw PackError("$id 需要完整的标签 ID")
                val foods = strings(id)
                if (foods.any { !food.matches(it) }) throw PackError("$id 需要完整的餐品 ID")
                foods.toSet()
            })
            else -> throw PackError("不支持的标签文件")
        }
    }
}

internal sealed interface PackLabelFile
internal data class PackFacet(val id: String, val name: String) : PackLabelFile
internal data class PackTag(val id: String, val name: String, val facet: String) : PackLabelFile
internal data class PackBindings(val links: Map<String, Set<String>>) : PackLabelFile
