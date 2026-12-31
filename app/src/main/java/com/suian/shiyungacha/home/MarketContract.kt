package com.suian.shiyungacha

import java.io.File
import java.io.InputStream

/** 目录、制作者的餐品和本机单品互相独立。订阅从用户确认的地址建立，目录内的作者或主页不决定更新权。 */
internal data class MarketItem(
    val id: String, val packId: String, val version: String, val name: String,
    val description: String, val theme: String, val categories: List<String>,
    val tags: List<String>, val aliases: List<String>, val featured: Boolean,
    val bytes: Long, val sha256: String, val url: String, val preview: String,
    val previewSha256: String, val minFormat: Int,
    // 由本机随附的精选目录核对，不从远端目录读这个标记。
    val bundled: Boolean = false,
) {
    val slug get() = id.substringAfter(":food/")
    val compatible get() = minFormat == 1
}

internal data class MarketSource(
    val namespace: String, val name: String, val author: String, val license: String,
    val description: String, val homepage: String, val revision: Long,
    val subscriptionId: String, val foods: List<MarketItem>, val endpoint: String,
    val offline: Boolean = false,
) {
    // 相同目录取消后再打开也要重新查磁盘，不能借上一次候选的内存图跳过持久化。
    val previewScope = Any()
    // subscriptionId 是首次绑定的规范地址。确认换源只切换 endpoint，已安装项仍属于同一订阅。
    val builtIn get() = namespace == "shiyun"
    val official get() = builtIn && !offline && endpoint == MARKET_OFFICIAL
    val location get() = when {
        offline -> "本机 ZIP"
        endpoint.startsWith("https://github.com/") && endpoint.endsWith("/releases/latest/download/shiyun-index.json") ->
            endpoint.substringBeforeLast("/releases/latest/download/")
        else -> endpoint
    }
    fun local(item: MarketItem) = offline || item.bundled
}

/** 下载临时文件的生命周期由调用方负责，提交只读取。 */
internal data class MarketFile(val source: MarketSource, val item: MarketItem, val file: File)
internal data class MarketInstalled(
    val id: String, val version: String, val name: String, val subscriptionId: String,
    val enabled: Boolean, val canRollback: Boolean, val sourceName: String,
)
internal enum class MarketEdit { ENABLE, DISABLE, REMOVE, ROLLBACK }

internal interface MarketFeed {
    fun sources(): List<MarketSource>
    fun inspect(address: String): MarketSource
    fun inspectZip(input: InputStream): MarketSource
    fun previous(candidate: MarketSource): MarketSource?
    fun subscribe(candidate: MarketSource): List<MarketSource>
    fun discardCandidate()
    fun unsubscribe(source: MarketSource): List<MarketSource>
    fun refresh(source: MarketSource): List<MarketSource>
    fun preview(source: MarketSource, item: MarketItem): ByteArray?
    fun download(source: MarketSource, item: MarketItem): MarketFile
}

internal data class MarketView(
    val sources: List<MarketSource> = emptyList(),
    val installed: Map<String, MarketInstalled> = emptyMap(),
    val missing: Set<String> = emptySet(),
    val candidate: MarketSource? = null,
    val replacing: MarketSource? = null,
    val busy: String? = null,
    val message: String? = null,
    val error: String? = null,
    val cancellable: Boolean = false,
)

internal interface MarketActions {
    fun close()
    fun inspect(address: String)
    fun pickZip()
    fun subscribe()
    fun discardCandidate()
    fun unsubscribe(source: MarketSource)
    fun refresh(source: MarketSource)
    suspend fun preview(source: MarketSource, item: MarketItem): ByteArray?
    fun install(items: List<MarketItem>)
    fun edit(id: String, change: MarketEdit)
}
