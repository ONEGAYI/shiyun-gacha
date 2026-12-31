package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.io.File

private fun MarketCopy.json() = JSONObject().put("file", pack.file.name).put("subscriptionId", subscriptionId)
    .put("source", sourceName).put("sha256", sha256)

/** 与资源包排序共享一个索引，避免先换菜、后写来源或启停状态。 */
internal fun MarketLayer.writeIndex(data: JSONObject) {
    data.put("version", 2)
    data.put("market", JSONArray(items.map { (id, item) ->
        JSONObject().put("id", id).put("enabled", item.enabled)
            .put("current", item.current.json()).put("previous", item.previous?.json())
    }))
}

internal fun readMarketLayer(
    rows: JSONArray, archives: Map<String, File>, failures: MutableList<String>, load: (File) -> ResourcePack,
): MarketLayer {
    val items = linkedMapOf<String, MarketChange>()
    for (i in 0 until rows.length()) {
        val row = rows.getJSONObject(i)
        val id = row.getString("id")
        require(PackSchema.food.matches(id) && id !in items)
        fun readCopy(entry: JSONObject, label: String): MarketCopy? {
            return try {
                val file = archives[entry.getString("file")] ?: throw PackError("找不到本机副本")
                val copy = MarketCopy(load(file), entry.getString("subscriptionId"), entry.getString("source"),
                    entry.getString("sha256"))
                copy.verify()
                if (copy.pack.foods.keys != setOf(id)) throw PackError("餐品 ID 不符")
                copy
            } catch (e: PackError) {
                failures.add("$id · $label：${e.message}")
                null
            }
        }

        val current = readCopy(row.getJSONObject("current"), "本机餐品")
        val previous = row.optJSONObject("previous")?.let { readCopy(it, "餐品上一版") }
        // 坏副本需先在设置中确认清理，不自动启用上一版。
        if (current != null) items[id] = MarketChange(current, previous, row.getBoolean("enabled"))
        else if (previous != null) items[id] = MarketChange(previous, enabled = false)
    }
    return MarketLayer(items)
}
