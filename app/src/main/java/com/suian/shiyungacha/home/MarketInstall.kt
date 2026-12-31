package com.suian.shiyungacha

import java.io.InputStream

/** 精选与初始订阅以 APK 随附目录为准，不依赖订阅缓存或本地整包。 */
internal class MarketAssets(private val openAsset: (String) -> InputStream) {
    val official by lazy { readOfficialMarket(openAsset) }

    fun featured() = official.foods.filter { it.featured }.map { item ->
        MarketInstall(official, item) { openAsset("market/" + item.url.substringAfterLast('/')) }
    }
}

/** 精选和用户确认的下载共用同一条暂存、验包和切换路径。 */
internal class MarketInstall(val source: MarketSource, val item: MarketItem, val open: () -> InputStream)

internal fun PackLibrary.checkedBatch(incoming: List<MarketInstall>): List<MarketInstall> {
    val owners = market.values.associate { it.id.substringBefore(':') to it.subscriptionId }.toMutableMap()
    val result = linkedMapOf<String, MarketInstall>()
    for (request in incoming) {
        val source = request.source
        val item = request.item
        val scope = source.namespace
        if (item !in source.foods || item.id != "$scope:food/${item.slug}" || item.packId != "@$scope/food-${item.slug}")
            throw PackError("${item.name} 与来源目录不符，请重新检查更新")
        if (owners.getOrPut(scope) { source.subscriptionId } != source.subscriptionId)
            throw PackError("${item.name} 与已安装餐品的来源不同，不能替换")
        if (!item.compatible) throw PackError("${item.name} 需要更新应用后再安装")
        val existing = market[item.id]
        if (existing != null && PackSchema.meets(existing.version, item.version))
            throw PackError("${item.name} 已安装相同或更新的版本")
        val previous = marketLayer.items[item.id]?.previous
        if (previous?.pack?.manifest?.version == item.version && previous.sha256 != item.sha256)
            throw PackError("${item.name} 同一版本的内容已变更，不能替换")
        val other = result.getOrPut(item.id) { request }
        if (other.item != item) throw PackError("同一批里有不同的 ${item.id}，请重新选择")
    }
    return result.values.toList()
}

internal fun ResourcePack.checkMarketDish(item: MarketItem) {
    val food = foods[item.id]
    if (file.length() != item.bytes || manifest.id != item.packId || manifest.version != item.version || food?.name != item.name)
        throw PackError("${item.name} 的大小、包 ID、版本或菜名与目录不符")
    if (manifest.dependencies.isNotEmpty() || paths.any { path ->
            foodIdAt(path)?.let { it != item.id } == true
        }) throw PackError("单菜包不得依赖或覆盖其他餐品")
    val scope = item.id.substringBefore(':')
    val tags = labelFiles.values.filterIsInstance<PackTag>()
    val facets = labelFiles.values.filterIsInstance<PackFacet>()
    if (tags.size + facets.size != labelFiles.size ||
        tags.any { !it.id.startsWith("$scope:") } || facets.any { !it.id.startsWith("$scope:") } ||
        food.tags.toSet() != tags.map { it.id }.toSet() || tags.map { it.facet }.toSet() != facets.map { it.id }.toSet())
        throw PackError("${item.name} 只能携带本菜用到的本来源标签和分栏，且不能缺项")
}
