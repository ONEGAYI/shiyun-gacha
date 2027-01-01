package com.suian.shiyungacha

import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.json.JSONArray
import org.json.JSONObject
import org.junit.rules.TemporaryFolder

internal data class OfficialPack(val bundle: BundledPack, val file: File, val foods: List<JSONObject>)

internal fun repositoryLock() = sequenceOf(File("art/official.lock.json"), File("../art/official.lock.json"))
    .first { it.isFile }

/** 只供 JVM 实包对照。目录数组决定顺序，锁的对象键和磁盘文件都不能充当清单。 */
internal fun officialPacks(lock: JSONObject, env: Map<String, String>): List<OfficialPack> {
    require(lock.opt("format") == 1) { "不支持的随附包快照格式" }
    val catalog = lock.getJSONObject("catalog")
    val entries = lock.getJSONObject("packs")
    val directory = env["SHIYUN_PACK_DIR"]?.let(::File)
    val legacy = !catalog.has("packs")
    val keys = if (legacy) {
        require(directory == null && "SHIYUN_BASE_PACK" in env) { "缺少 catalog.packs" }
        BundledPack.legacy.map { it.key }
    } else {
        val list = requireNotNull(catalog.optJSONArray("packs")) { "catalog.packs 需要数组" }
        List(list.length()) { requireNotNull(list.opt(it) as? String) { "包名必须是字符串" } }
    }
    require(keys.isNotEmpty() && keys.size == entries.length() && keys.toSet() == entries.keys().asSequence().toSet()) {
        "catalog.packs 与锁内 packs 必须非空且一一对应"
    }
    val bundles = keys.map { key ->
        val manifest = entries.getJSONObject(key).getJSONObject("manifest")
        val bundle = BundledPack(key, manifest.getString("name"))
        require(manifest.opt("id") == bundle.id) { "整包 ID 不符：$key" }
        bundle
    }
    val foods = catalog.getJSONArray("foods")
    val rows = List(foods.length()) { foods.getJSONObject(it) }
    require(rows.distinctBy { it.getString("id") }.size == rows.size) { "目录含有重复餐品 ID" }
    val groups = rows.groupBy { row ->
        if (legacy && !row.has("pack")) "base"
        else requireNotNull(row.opt("pack") as? String) { "餐品须声明所属包：${row.getString("id")}" }
    }
    require(groups.keys == keys.toSet()) { "目录含有空包或未声明的包" }
    return bundles.map { bundle ->
        val name = bundle.path.substringAfter('/')
        val file = if (directory != null) File(directory, name) else {
            val base = File(env.getValue("SHIYUN_BASE_PACK"))
            val override = when (bundle.key) {
                "base" -> base
                "drinks-soups" -> env["SHIYUN_DRINKS_SOUPS_PACK"]?.let(::File)
                "western" -> env["SHIYUN_WESTERN_PACK"]?.let(::File)
                else -> null
            }
            override ?: File(base.parentFile, name)
        }
        OfficialPack(bundle, file, groups.getValue(bundle.key))
    }
}

/** 按旧菜单的模型键从锁定目录取定义，走正式读包路径，不依赖餐品仓或本地成品。 */
internal fun TemporaryFolder.baseDefinitions(only: List<Food> = LegacyFoods.menuZipV1): ResourcePack {
    val keys = only.map { it.key }.toSet()
    val lock = JSONObject(repositoryLock().readText())
    require(lock.get("format") == 1) { "不支持的随附包快照格式" }
    val source = lock.getJSONObject("catalog")
    // 各包的旧模型合成一份历史测试样本，不假定这批成品仍有 base。
    val manifest = lock.getJSONObject("packs").optJSONObject("base")?.getJSONObject("manifest")
        ?: JSONObject("""{"format":1,"id":"@shiyun/base","name":"旧菜单样本","version":"1.0.0","authors":["测试"]}""")
    val archive = newFile()
    ZipOutputStream(archive.outputStream()).use { zip ->
        fun add(path: String, value: JSONObject) {
            zip.putNextEntry(ZipEntry(path))
            zip.write(value.toString().encodeToByteArray())
            zip.closeEntry()
        }
        // 这个测试包只含定义，不能声明包内不存在的贴图。
        add("manifest.json", manifest.apply { remove("textureLayouts") })
        val foods = source.getJSONArray("foods")
        for (i in 0 until foods.length()) {
            val row = foods.getJSONObject(i)
            if (row.getString("model") !in keys) continue
            val tags = row.getJSONArray("tags")
            add("assets/shiyun/food/" + row.getString("id") + "/food.json",
                JSONObject().put("name", row.getString("name")).put("categories", row.getJSONArray("categories"))
                    .put("tags", JSONArray(List(tags.length()) { "shiyun:tag/" + tags.getString(it) })))
        }
        val axes = source.getJSONObject("facets")
        for (axis in axes.keys()) {
            val value = axes.getJSONObject(axis)
            add("assets/shiyun/facet/$axis.json", JSONObject().put("name", value.getString("name")))
            val tags = value.getJSONObject("tags")
            for (key in tags.keys()) add("assets/shiyun/tag/$key.json",
                JSONObject().put("name", tags.getString(key)).put("facet", "shiyun:facet/$axis"))
        }
    }
    return PackArchive.read(archive)
}
