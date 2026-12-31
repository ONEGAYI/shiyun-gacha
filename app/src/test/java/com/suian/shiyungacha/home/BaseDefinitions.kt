package com.suian.shiyungacha

import java.io.File
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream
import org.json.JSONArray
import org.json.JSONObject
import org.junit.rules.TemporaryFolder

/** 按旧菜单的模型键从锁定目录取定义，走正式读包路径，不依赖餐品仓或本地成品。 */
internal fun TemporaryFolder.baseDefinitions(only: List<Food> = LegacyFoods.menuZipV1): ResourcePack {
    val keys = only.map { it.key }.toSet()
    val lock = JSONObject(File("../art/official.lock.json").readText())
    require(lock.get("format") == 1) { "不支持的随附包快照格式" }
    val source = lock.getJSONObject("catalog")
    val manifest = lock.getJSONObject("packs").getJSONObject("base").getJSONObject("manifest")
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
