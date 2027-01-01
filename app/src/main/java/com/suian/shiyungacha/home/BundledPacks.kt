package com.suian.shiyungacha

import java.io.InputStream

private val reservedFile = Regex("con|prn|aux|nul|(?:com|lpt)[1-9]")

/** 整包对照入口的声明；标题来自清单，不能参与 ID 匹配。 */
internal data class BundledPack(val key: String, val title: String) {
    val id = "@shiyun/$key"
    init {
        require(PackSchema.packageId.matches(id) && !reservedFile.matches(key)) { "随附包名无效：$key" }
    }
    val path = "packs/$key.sypack"

    companion object {
        // 只保留旧版无清单调用和当时的补包提示，不随新批次更新。
        val BASE = BundledPack("base", "基础包")
        val DRINKS_SOUPS = BundledPack("drinks-soups", "饮品与汤包")
        val WESTERN = BundledPack("western", "西餐包")
        val legacy = listOf(BASE, DRINKS_SOUPS, WESTERN)
    }
}

/** 旧的单包入口由调用方决定 ID；有声明的整包必须逐个核对。 */
internal class BundledSource(val expectedId: String?, val open: () -> InputStream)
