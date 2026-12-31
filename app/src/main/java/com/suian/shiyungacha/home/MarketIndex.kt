package com.suian.shiyungacha

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.security.MessageDigest
import java.util.concurrent.CancellationException

internal const val MARKET_INDEX = "shiyun-index.json"
internal const val MARKET_OFFICIAL = "https://github.com/onegayi/shiyun-food/releases/latest/download/$MARKET_INDEX"
internal const val MARKET_INDEX_LIMIT = 2 * 1024 * 1024L
internal const val MARKET_DISHES = 1024
internal const val MARKET_PACK_LIMIT = 128 * 1024 * 1024L
internal const val MARKET_THUMB_LIMIT = 512 * 1024L

private val scope = Regex(PackSchema.SEG)
private val hash = Regex("[a-f0-9]{64}")

internal inline fun <T> marketRead(message: String, block: () -> T): T = try {
    block()
} catch (e: CancellationException) {
    throw e
} catch (e: PackError) {
    throw e
} catch (_: Exception) {
    throw PackError(message)
}

internal fun ByteArray.marketHex() = joinToString("") { (it.toInt() and 255).toString(16).padStart(2, '0') }

/** 不能信任 Content-Length 或 ZIP 头。到达上限后只多探测一个字节。 */
internal fun InputStream.copyMarket(out: OutputStream?, limit: Long, digest: MessageDigest? = null): Long {
    val buffer = ByteArray(32 * 1024)
    var total = 0L
    while (true) {
        if (Thread.currentThread().isInterrupted) throw CancellationException()
        val read = read(buffer, 0, minOf(buffer.size.toLong(), limit - total + 1).toInt())
        if (read == -1) return total
        if (read <= 0 || total + read > limit) throw PackError("餐品文件超出允许大小，请检查来源")
        out?.write(buffer, 0, read)
        digest?.update(buffer, 0, read)
        total += read
    }
}

internal fun InputStream.marketBytes(limit: Long): ByteArray = ByteArrayOutputStream().let {
    copyMarket(it, limit)
    it.toByteArray()
}

private fun JSONObject.text(key: String) = PackSchema.label(opt(key), key)
private fun JSONObject.labels(key: String): List<String> {
    val array = getJSONArray(key)
    require(array.length() <= 512)
    return List(array.length()) { PackSchema.label(array.get(it), key) }
}

private fun JSONObject.number(key: String): Long {
    val value = get(key)
    require(value is Long || value is Int)
    return (value as Number).toLong().also { require(it > 0) }
}

private fun JSONObject.description() = (get("description") as String).also {
    require(it.length <= 4096 && Charsets.UTF_8.newEncoder().canEncode(it))
}

private fun JSONObject.file(key: String, name: String) = (get(key) as String).also {
    if (it != name) {
        val path = marketUri(it).rawPath
        require(path.endsWith("/$name") && path.split('/').none { part -> part.equals("latest", true) })
    }
}

private fun JSONObject.item(namespace: String): MarketItem {
    val id = text("id")
    val packId = text("packId")
    val slug = id.substringAfter(":food/")
    val version = text("version")
    require(PackSchema.food.matches(id) && id == "$namespace:food/$slug")
    require(PackSchema.packageId.matches(packId) && packId == "@$namespace/food-$slug")
    require(PackSchema.parts(version).joinToString(".") == version)
    return MarketItem(
        id, packId, version, text("name"), description(), text("theme"),
        labels("categories"), labels("tags"), labels("aliases"), get("featured") as Boolean,
        number("bytes").also { require(it <= MARKET_PACK_LIMIT) }, text("sha256").also { require(hash.matches(it)) },
        file("url", "dish-$slug-$version.sypack"), file("preview", "thumb-$slug.webp"),
        text("previewSha256").also { require(hash.matches(it)) }, (get("minFormat") as Int).also { require(it > 0) },
    )
}

/** 只读取目录内容。地址来自用户输入或应用配置，不允许目录替换它。 */
internal fun readMarketIndex(bytes: ByteArray, endpoint: String, offline: Boolean = false): MarketSource =
    marketRead("餐品目录格式不符，请核对来源") {
        require(bytes.size in 1..MARKET_INDEX_LIMIT && offline == endpoint.isEmpty())
        with(ArchiveJson(bytes, 16, MARKET_DISHES, setOf("revision")).read()) {
            val namespace = text("namespace")
            require(length() == 9 && get("format") == 2 && scope.matches(namespace))
            val homepage = get("homepage") as String
            if (homepage.isNotEmpty()) marketUri(homepage)
            val items = getJSONArray("foods")
            val foods = List(items.length()) { items.getJSONObject(it).item(namespace) }
            require(foods.isNotEmpty() && foods.distinctBy { it.id }.size == foods.size)
            MarketSource(
                namespace, text("name"), text("author"), text("license"), description(),
                homepage, number("revision"), endpoint.ifEmpty { "zip:$namespace" }, foods, endpoint, offline,
            )
        }
    }

/** 精选清单和官方初始地址只从 APK 获取。 */
internal fun readOfficialMarket(asset: (String) -> InputStream): MarketSource =
    marketRead("无法读取应用随附的餐品目录") {
        val bytes = asset("market/$MARKET_INDEX").use { it.marketBytes(MARKET_INDEX_LIMIT) }
        val source = readMarketIndex(bytes, MARKET_OFFICIAL)
        require(source.official)
        source.copy(foods = source.foods.map { it.copy(bundled = it.featured) })
    }
