package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import java.security.KeyPairGenerator
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.Signature
import java.security.spec.ECGenParameterSpec
import java.util.Base64

/** 只用于本地测试的发布者，直接对含空白的原始 UTF-8 签名，应用不得重排 JSON 后验签。 */
internal class MarketFixture(seed: Long = 7L, curve: String = "secp256r1") {
    private val random = SecureRandom.getInstance("SHA1PRNG").apply { setSeed(seed) }
    private val pair = KeyPairGenerator.getInstance("EC").run {
        initialize(ECGenParameterSpec(curve), random)
        generateKeyPair()
    }
    private val base64 = Base64.getEncoder()
    fun hash(data: ByteArray) = MessageDigest.getInstance("SHA-256").digest(data)
        .joinToString("") { "%02x".format(it) }
    val fingerprint = hash(pair.public.encoded)
    val pack = "一杯咖啡".encodeToByteArray()
    val thumb = "缩略图".encodeToByteArray()

    fun catalog(
        ns: String = "shiyun", revision: Long = 1L, version: String = "1.0.0", dish: ByteArray = pack,
    ): JSONObject {
        val item = JSONObject()
            .put("id", "$ns:food/coffee").put("packId", "@$ns/food-coffee")
            .put("version", version).put("name", "咖啡").put("description", "")
            .put("theme", "饮品与甜点").put("featured", false)
            .put("categories", JSONArray().put("饮品")).put("tags", JSONArray().put("冲调"))
            .put("aliases", JSONArray()).put("minFormat", 1)
            .put("bytes", dish.size).put("sha256", hash(dish))
            .put("url", "dish-coffee-$version.sypack")
            .put("preview", "thumb-coffee.webp").put("previewSha256", hash(thumb))
        return JSONObject().put("namespace", ns).put("name", "小食堂").put("author", "小郑")
            .put("license", "CC0").put("description", "家常菜")
            .put("homepage", "https://github.com/Home/dishes").put("revision", revision)
            .put("foods", JSONArray().put(item))
    }

    fun sign(json: JSONObject = catalog()) = sign(json.toString(2))
    fun sign(text: String): ByteArray {
        val data = text.encodeToByteArray()
        val signature = Signature.getInstance("SHA256withECDSA").run {
            initSign(pair.private, random)
            update(data)
            sign()
        }
        return JSONObject().put("format", 1).put("key", base64.encodeToString(pair.public.encoded))
            .put("signature", base64.encodeToString(signature)).put("payload", base64.encodeToString(data))
            .toString().encodeToByteArray()
    }
}

class MarketIndexTest {
    private val author = MarketFixture()

    @Test fun aValidSignatureDoesNotAuthorizeAnUnsupportedKeyOrAnAmbiguousCatalog() {
        fun reject(bytes: ByteArray) = assertThrows(PackError::class.java) {
            readOfficialMarket { bytes.inputStream() }
        }
        reject(MarketFixture(curve = "secp384r1").sign())
        reject(author.sign(author.catalog("campus")))
        reject(author.sign(author.catalog(revision = 0)))
        val repeated = author.catalog().apply { getJSONArray("foods").put(getJSONArray("foods").get(0)) }
        reject(author.sign(repeated))
        reject(author.sign(author.catalog().toString().replaceFirst("{", """{"revision":1,""")))
        reject(author.sign().plus(ByteArray(2 * 1024 * 1024)))
        for ((key, badValue) in listOf(
                "id" to "campus:food/coffee", "packId" to "@shiyun/base",
                "version" to "latest", "version" to "01.0.0", "name" to "\n",
                "bytes" to "512", "bytes" to 0, "bytes" to (128 * 1024 * 1024 + 1),
                "minFormat" to 0, "featured" to 1, "sha256" to "bad",
                "url" to "../dish-coffee-1.0.0.sypack",
                "url" to "https://cdn.test/latest/dish-coffee-1.0.0.sypack",
                "preview" to "http://cdn.test/thumb-coffee.webp",
                "preview" to "https://127.0.0.1/thumb-coffee.webp",
                "preview" to "https://cdn.test/%2e%2e/thumb-coffee.webp",
                "preview" to "https://user@cdn.test/thumb-coffee.webp",
                "previewSha256" to "0".repeat(63),
            )) {
            val catalog = author.catalog()
            catalog.getJSONArray("foods").getJSONObject(0).put(key, badValue)
            reject(author.sign(catalog))
        }
        val future = author.catalog(revision = 3_000_000_000L)
        future.getJSONArray("foods").getJSONObject(0).put("minFormat", 2)
            .put("url", "https://cdn.test/stable/v1/dish-coffee-1.0.0.sypack")
        val source = readOfficialMarket { author.sign(future).inputStream() }
        assertEquals(3_000_000_000L, source.revision)
        assertFalse(source.foods.single().compatible)
    }

    @Test fun apkAuthenticatesTheOriginalPayloadAndPinsTheDerPublicKey() {
        val envelope = author.sign()
        val source = readOfficialMarket { path ->
            assertEquals("market/shiyun-index.json", path)
            envelope.inputStream()
        }
        assertEquals(author.fingerprint, source.fingerprint)
        assertEquals("https://github.com/ONEGAYI/shiyun-food/releases/latest/download/shiyun-index.json", source.endpoint)
        assertTrue(source.official)
        val coffee = source.foods.single()
        assertEquals("shiyun:food/coffee", coffee.id)
        assertEquals(listOf("饮品"), coffee.categories)
        assertEquals(listOf("冲调"), coffee.tags)
        assertEquals(author.pack.size.toLong(), coffee.bytes)
        val tampered = JSONObject(envelope.decodeToString()).put("payload",
            Base64.getEncoder().encodeToString(author.catalog(revision = 2).toString().encodeToByteArray()))
        assertThrows(PackError::class.java) {
            readOfficialMarket { tampered.toString().byteInputStream() }
        }
    }
}
