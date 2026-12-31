package com.suian.shiyungacha

import java.io.InputStream

/** 首次交付按声明顺序排在已有包之后；设置页仍可单独取出任意一包。 */
internal enum class BundledPack(key: String, val title: String) {
    BASE("base", "基础包"),
    DRINKS_SOUPS("drinks-soups", "饮品与汤包"),
    WESTERN("western", "西餐包");

    val id = "@shiyun/$key"
    val path = "packs/$key.sypack"
}

/** 旧的单包入口由调用方决定 ID；家庭版每个随附文件都有确定的 ID。 */
internal class BundledSource(val expectedId: String?, val open: () -> InputStream)
