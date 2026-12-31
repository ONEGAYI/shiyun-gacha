package com.suian.shiyungacha

import java.io.File
import java.security.MessageDigest

/** 私有副本独立于订阅和下载缓存。索引只记订阅编号、摘要和副本名，展示信息从包本身读。 */
internal data class MarketCopy(
    val pack: ResourcePack, val subscriptionId: String, val sourceName: String, val sha256: String,
) {
    fun verify() {
        if (pack.file.marketDigest() != sha256) throw PackError("${pack.manifest.id} 与目录校验值不符，请重新下载")
    }
}

internal fun File.marketDigest(): String {
    val hash = MessageDigest.getInstance("SHA-256")
    inputStream().buffered().use { input ->
        val buffer = ByteArray(64 * 1024)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            hash.update(buffer, 0, count)
        }
    }
    return hash.digest().marketHex()
}

internal data class MarketChange(
    val current: MarketCopy, val previous: MarketCopy? = null, val enabled: Boolean = true,
)

/** 市场单菜只来自已确认的目录。整包可以覆盖展示文件，但不会参与计版和回退。 */
internal class MarketLayer(val items: Map<String, MarketChange> = emptyMap()) {
    val copies = items.values.flatMap { listOfNotNull(it.current, it.previous) }
    val active = items.values.filter { it.enabled }.map { it.current.pack }
    val installed = items.mapValues { (id, item) ->
        val copy = item.current
        MarketInstalled(id, copy.pack.manifest.version, copy.pack.foods.getValue(id).name,
            copy.subscriptionId, item.enabled, item.previous != null, copy.sourceName)
    }

    /** 同一来源下，定义的稳定路径含命名空间。不能因安装顺序让同版的含义变化。 */
    init {
        val definitions = mutableMapOf<Pair<String, String>, PackLabelFile>()
        for (copy in copies) for ((path, file) in copy.pack.labelFiles) {
            val key = path to copy.pack.manifest.version
            if (definitions.getOrPut(key) { file } != file)
                throw PackError("$path 在同一版本的定义不同，请联系餐品作者")
        }
    }

    /** 保持餐品顺序；共享标签只取启用项中最新的定义，手工覆盖仍按整包排序参与。 */
    val labels = buildMap<String, ResourcePack> {
        for (pack in active) for (path in pack.labelFiles.keys) {
            val current = get(path)
            if (current == null || !PackSchema.meets(current.manifest.version, pack.manifest.version))
                put(path, pack)
        }
    }

    fun edit(id: String, change: MarketEdit): MarketLayer {
        val item = items[id] ?: throw PackError("找不到已安装的餐品，请重新打开市场")
        val updated = when (change) {
            MarketEdit.REMOVE -> return MarketLayer(items - id)
            MarketEdit.ENABLE -> item.copy(enabled = true)
            MarketEdit.DISABLE -> item.copy(enabled = false)
            MarketEdit.ROLLBACK -> item.copy(current = item.previous ?: throw PackError("没有可回退的上一版"),
                previous = item.current)
        }
        return MarketLayer(items + (id to updated))
    }
}
