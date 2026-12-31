package com.suian.shiyungacha

import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.OutputStream
import java.security.AlgorithmParameters
import java.security.KeyFactory
import java.security.MessageDigest
import java.security.Signature
import java.security.interfaces.ECPublicKey
import java.security.spec.ECGenParameterSpec
import java.security.spec.ECParameterSpec
import java.security.spec.X509EncodedKeySpec
import java.util.Base64
import java.util.concurrent.CancellationException

internal const val MARKET_INDEX = "shiyun-index.json"
internal const val MARKET_OFFICIAL = "https://github.com/ONEGAYI/shiyun-food/releases/latest/download/$MARKET_INDEX"
internal const val MARKET_INDEX_LIMIT = 2 * 1024 * 1024L
internal const val MARKET_DISHES = 1024
internal const val MARKET_PACK_LIMIT = 128 * 1024 * 1024L
internal const val MARKET_THUMB_LIMIT = 512 * 1024L

private val scope = Regex(PackSchema.SEG)
private val hash = Regex("[a-f0-9]{64}")
private val p256 by lazy {
    AlgorithmParameters.getInstance("EC").run {
        init(ECGenParameterSpec("secp256r1"))
        getParameterSpec(ECParameterSpec::class.java)
    }
}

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

/** 先验原始 payload 再解释字段；APK、ZIP、远端和私有缓存走同一条读取路径。 */
internal fun readMarketIndex(envelope: ByteArray, endpoint: String, offline: Boolean = false): MarketSource =
    marketRead("餐品目录格式或签名有误，请核对来源") {
        require(envelope.size <= MARKET_INDEX_LIMIT)
        val signed = ArchiveJson(envelope, 4, 0).read()
        require(signed.get("format") == 1)
        fun decode(field: String): ByteArray {
            val value = signed.get(field) as String
            return Base64.getDecoder().decode(value).also { require(Base64.getEncoder().encodeToString(it) == value) }
        }
        val key = decode("key")
        val signature = decode("signature")
        require(key.size == 91 && signature.size in 8..72)
        val payload = decode("payload")
        val publicKey = KeyFactory.getInstance("EC").generatePublic(X509EncodedKeySpec(key)) as ECPublicKey
        val params = publicKey.params
        require(publicKey.encoded.contentEquals(key) && params.curve == p256.curve &&
            params.generator == p256.generator && params.order == p256.order && params.cofactor == p256.cofactor)
        val verifier = Signature.getInstance("SHA256withECDSA")
        verifier.initVerify(publicKey)
        verifier.update(payload)
        if (!verifier.verify(signature)) throw PackError("餐品目录验签失败，请核对来源")
        val fingerprint = MessageDigest.getInstance("SHA-256").digest(key).marketHex()
        with(ArchiveJson(payload, 16, MARKET_DISHES, setOf("revision")).read()) {
            val namespace = text("namespace")
            require(length() == 8 && scope.matches(namespace))
            val homepage = get("homepage") as String
            if (homepage.isNotEmpty()) marketUri(homepage)
            val items = getJSONArray("foods")
            val foods = List(items.length()) { items.getJSONObject(it).item(namespace) }
            require(foods.isNotEmpty() && foods.distinctBy { it.id }.size == foods.size)
            MarketSource(
                namespace, text("name"), text("author"), text("license"), description(),
                homepage, number("revision"), fingerprint, foods, endpoint, offline,
            )
        }
    }

/** 这里的信任锚来自 APK，绝不从订阅缓存加载。 */
internal fun readOfficialMarket(asset: (String) -> InputStream): MarketSource =
    marketRead("无法读取应用随附的餐品目录") {
        val bytes = asset("market/$MARKET_INDEX").use { it.marketBytes(MARKET_INDEX_LIMIT) }
        val source = readMarketIndex(bytes, MARKET_OFFICIAL)
        require(source.official)
        source.copy(foods = source.foods.map { it.copy(bundled = it.featured) })
    }
