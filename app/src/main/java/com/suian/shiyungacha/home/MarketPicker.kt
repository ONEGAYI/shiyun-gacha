package com.suian.shiyungacha

import java.util.concurrent.CancellationException

private val marketWords = Regex("""[\s\p{Z}]+""")

internal enum class MarketTab { BROWSE, INSTALLED, UPDATES, MISSING }

/** 摘要相符的社区小图也可能无法解码；仅该格改用字牌。 */
internal fun <T> marketThumbnail(data: ByteArray, decode: (ByteArray, Int) -> T?): T? = try {
    decode(data, 384)
} catch (cancel: CancellationException) {
    throw cancel
} catch (_: RuntimeException) {
    null
}

internal fun marketSize(bytes: Long): String {
    if (bytes < 1024L) return "$bytes B"
    if (bytes < 1L.shl(20)) return "${(bytes + 1023) / 1024} KiB"
    val (scale, unit) = if (bytes < 1L.shl(30)) 1L.shl(20) to "MiB" else 1L.shl(30) to "GiB"
    val tenths = (bytes * 10 + scale - 1) / scale
    val fraction = if (tenths % 10 == 0L) "" else ".${tenths % 10}"
    return "${tenths / 10}$fraction $unit"
}

/** 批次只认当前列表里明确选中的单菜；随附文件和离线目录都不计流量。 */
internal class MarketBatch(visible: List<MarketRow>, selected: Set<String>) {
    val rows = visible.filter { it.offer != null && it.id in selected }.distinctBy { it.id }
    val items = rows.map { requireNotNull(it.offer) }
    val newCount = rows.count { it.local == null }
    val updateCount = rows.size - newCount
    val bytes = items.sumOf { it.bytes }
    val onlineBytes = rows.sumOf { if (it.offline) 0L else requireNotNull(it.offer).bytes }
}

internal class MarketRow(
    val id: String, val source: MarketSource?, val item: MarketItem?, val local: MarketInstalled?,
) {
    val offline = source != null && item != null && source.local(item)

    // 详情、按主题下载和全部更新共用同一份判断，回退和启用必须另经确认。
    val offer = item?.takeIf { dish ->
        dish.compatible && (local == null || local.enabled && source?.subscriptionId == local.subscriptionId &&
            !PackSchema.meets(local.version, dish.version))
    }

    val namespace = id.substringBefore(':')
    val searchText by lazy {
        buildList {
            add(id)
            if (local != null) { add(local.name); add(local.sourceName) }
            if (source != null) { add(source.name); add(source.author) }
            if (item != null) {
                add(item.name); add(item.theme); addAll(item.aliases)
                addAll(item.categories); addAll(item.tags)
            }
        }.joinToString(" ").lowercase()
    }
}

internal class MarketPicker(view: MarketView) {
    private val catalog = buildMap {
        for (source in view.sources) for (item in source.foods) {
            put(item.id, MarketRow(item.id, source, item, view.installed[item.id]))
        }
    }
    // 取消订阅后仍能管理本机版本；补齐时没有目录记录的 ID 也要能辨认。
    private val rows = catalog.values.toList()
    val updates = rows.filter { it.local != null && it.offer != null }
    val installed = view.installed.map { (id, local) -> catalog[id] ?: MarketRow(id, null, null, local) }
    val missing = view.missing.map { id -> catalog[id] ?: MarketRow(id, null, null, view.installed[id]) }

    fun shown(
        tab: MarketTab, query: String = "", theme: String? = null,
        namespace: String? = null, category: String? = null,
    ): List<MarketRow> {
        val words = if (query.isBlank()) emptyList() else query.trim().lowercase().split(marketWords)
        val shelf = when (tab) {
            MarketTab.BROWSE -> rows
            MarketTab.INSTALLED -> installed
            MarketTab.UPDATES -> updates
            MarketTab.MISSING -> missing
        }
        if (theme == null && category == null && namespace == null && words.isEmpty()) return shelf
        return shelf.filter { row ->
            (theme == null || theme == row.item?.theme) &&
                (namespace == null || namespace == row.namespace) &&
                (category == null || category in row.item?.categories.orEmpty()) &&
                words.all { it in row.searchText }
        }
    }
}
