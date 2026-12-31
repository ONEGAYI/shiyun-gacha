package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test
import java.util.concurrent.CancellationException

class MarketPickerTest {
    private fun food(slug: String, version: String = "1.0.0", origin: String = "shiyun") = MarketItem(
        "$origin:food/$slug", "@$origin/food-$slug", version, "咖啡", "", "饮品与甜点",
        listOf("饮品"), listOf("冲调"), listOf("拿铁"), false, 4096, "digest",
        "dish-$slug-$version.sypack", "thumb-$slug.webp", "thumb", 1,
    )

    private fun source(vararg foods: MarketItem, namespace: String = "shiyun") = MarketSource(
        namespace, "食运官方", "食运制作组", "CC0", "", "", 1, "known", foods.toList(),
        "https://example.org/shiyun-index.json",
    )

    private fun local(food: MarketItem, version: String = food.version) =
        MarketInstalled(food.id, version, food.name, "known", true, false, "食运官方")

    @Test fun rejoiningAnOldAddressNeverLooksLikeARefreshOrAChangeOfRepository() {
        val first = source(food("coffee"), namespace = "campus")
        val inactive = MarketView(replacing = first, candidate = first.copy(revision = 2))
        assertEquals("重新订阅", inactive.sourceAction)
        assertEquals("更新目录", inactive.copy(sources = listOf(first)).sourceAction)
        val other = first.copy(endpoint = "https://other.test/menu.json")
        assertEquals("确认换源", inactive.copy(candidate = other).sourceAction)
        val zip = first.copy(offline = true, endpoint = "")
        assertEquals("确认使用 ZIP", inactive.copy(candidate = zip).sourceAction)
    }

    @Test fun visibleRowsShareSuccessfulPicturesButAReopenedCandidateChecksDiskAgain() {
        val cache = MarketPictures<String>(8) { it.length }
        val first = source(food("coffee"))
        val row = cache.slot(first, "coffee-image")
        assertNull(row.value)
        // 列表上次没能读图。详情读成功后，列表不用再发起请求。
        cache.slot(first, "coffee-image").show("coffee")
        assertEquals("coffee", row.value)
        assertNull(cache.slot(first, "changed").value)
        // 取消候选会清理磁盘，重新预览等值目录时必须允许仓库重新填充。
        val again = first.copy()
        assertEquals(first, again)
        assertNull(cache.slot(again, "coffee-image").value)
        cache.slot(again, "coffee-image").show("coffee")
        assertNull(cache.slot(first, "coffee-image").value)
        assertEquals("coffee", row.value)
        assertEquals("coffee", cache.slot(again, "coffee-image").value)
    }

    @Test fun updatesOnlyIncludeCompatibleNewerVersionsFromTheSamePublisherForActiveInstalls() {
        val fresh = food("coffee", "1.10.0")
        val same = food("latte")
        val older = food("tea", "1.9.9")
        val paused = food("milk", "2.0.0")
        val other = food("water", "2.0.0")
        val future = food("lemon", "2.0.0").copy(minFormat = 2)
        val new = food("juice")
        val all = source(fresh, same, older, paused, other, future, new)
        val installed = listOf(
            local(fresh, "1.9.9"), local(same), local(older, "1.10.0"),
            local(paused, "1.0.0").copy(enabled = false),
            local(other, "1.0.0").copy(subscriptionId = "someone-else"), local(future, "1.0.0"),
        ).associateBy { it.id }

        val picker = MarketPicker(MarketView(listOf(all), installed))

        assertEquals(listOf(fresh.id), picker.updates.map { it.id })
    }

    @Test fun filterMatchesEveryWordOnOneDishAndKeepsSameNameSourcesDistinct() {
        val coffee = food("coffee")
        val rice = food("rice").copy(name = "白米饭", aliases = emptyList(), tags = listOf("蒸制"),
            categories = listOf("主食"), theme = "米饭与饭团")
        val campus = food("coffee", origin = "campus")
        val local = source(campus, namespace = "campus").copy(subscriptionId = "other", name = "小食堂")
        val picker = MarketPicker(MarketView(listOf(source(coffee, rice), local)))

        fun find(text: String, theme: String? = null, namespace: String? = null) =
            picker.shown(MarketTab.BROWSE, text, theme, namespace).map { it.id }

        assertEquals(listOf("campus:food/coffee"), find(" 拿铁　饮品\t冲调 CAMPUS:food/Coffee 食堂  "))
        assertTrue(find("蒸制 拿铁").isEmpty())
        assertEquals(listOf(coffee.id), find("咖啡", namespace = "shiyun"))
        assertEquals(listOf(coffee.id, campus.id), find("", "饮品与甜点"))
        assertEquals(listOf(rice.id), find("主食", "米饭与饭团"))
    }

    @Test fun missingShelfKeepsUnknownIdsAndUnsubscribedLocalDishesWithoutInventingDownloads() {
        val tea = food("tea", origin = "campus")
        val coffee = food("coffee")
        val view = MarketView(listOf(source(coffee, food("juice"))),
            installed = mapOf(tea.id to local(tea).copy(enabled = false, canRollback = true)),
            missing = linkedSetOf(coffee.id, tea.id, "home:food/bun"))
        val picker = MarketPicker(view)

        assertEquals(listOf("shiyun:food/coffee", "campus:food/tea", "home:food/bun"),
            picker.shown(MarketTab.MISSING).map { it.id })
        assertEquals(listOf(coffee), picker.missing.mapNotNull { it.offer })
        val saved = picker.shown(MarketTab.INSTALLED, "咖啡").single()
        assertTrue(saved.local!!.canRollback)
        assertFalse(saved.local.enabled)
        assertNull(saved.item)
    }

    @Test fun themeBatchDeduplicatesSelectedIdsAndCountsOnlyOnlineTransfersAgainstDataUse() {
        val coffee = food("coffee")
        val campus = food("coffee", origin = "campus").copy(bytes = 8192)
        val other = food("rice").copy(theme = "米饭与饭团")
        val tea = food("tea")
        val pause = food("milk")
        val offline = source(campus, namespace = "campus").copy(subscriptionId = "campus", offline = true)
        val picker = MarketPicker(MarketView(listOf(source(coffee, other, tea, pause), offline),
            mapOf(pause.id to local(pause).copy(enabled = false))))
        val shown = picker.shown(MarketTab.BROWSE, theme = "饮品与甜点")
        val batch = MarketBatch(shown + shown, setOf(coffee.id, campus.id, other.id, pause.id))

        assertEquals(listOf(coffee, campus), batch.items)
        assertEquals(12288L, batch.bytes)
        assertEquals(4096L, batch.onlineBytes)
        assertTrue(MarketBatch(shown, emptySet()).items.isEmpty())
    }

    @Test fun categoryFilterAndThemeComposeWithoutConfusingAMenuCategoryWithAMarketTheme() {
        val coffee = food("coffee")
        val cake = food("cake").copy(categories = listOf("点心", "甜品"))
        val picker = MarketPicker(MarketView(listOf(source(coffee, cake))))

        assertEquals(listOf(cake), picker.shown(MarketTab.BROWSE, theme = "饮品与甜点", category = "甜品")
            .map { it.item })
        assertTrue(picker.shown(MarketTab.BROWSE, category = "饮品与甜点").isEmpty())
    }

    @Test fun byteEstimatesNeverRoundDownTheTransferCost() {
        assertEquals("0 B", marketSize(0L))
        assertEquals("2 KiB", marketSize(1025L))
        assertEquals("1 MiB", marketSize(1048576L))
        assertEquals("1.1 MiB", marketSize(1048577L))
        assertEquals("2.1 GiB", marketSize(2147483649L))
    }

    @Test fun reviewSeparatesNewDishesAndUpdatesEvenWhenSelectingTheWholeTheme() {
        val update = food("coffee", "2.0.0")
        val fresh = food("cocoa")
        val older = food("tea")
        val picker = MarketPicker(MarketView(listOf(source(update, fresh, older)), mapOf(
            update.id to local(update, "1.0.0"), older.id to local(older, "1.1.0"),
        )))
        val checked = setOf(update.id, fresh.id, older.id)
        val batch = MarketBatch(picker.shown(MarketTab.BROWSE, theme = "饮品与甜点"), checked)

        assertEquals(1, batch.newCount)
        assertEquals(1, batch.updateCount)
        assertEquals(listOf(update, fresh), batch.items)
        assertEquals(listOf(update), MarketBatch(picker.shown(MarketTab.UPDATES), checked).items)
    }

    @Test fun badThumbnailFallsBackToTextWithoutSwallowingCancellation() {
        val data = byteArrayOf(1, 2, 3)
        assertNull(marketThumbnail<String>(data) { _, _ -> throw IllegalArgumentException("broken") })
        assertThrows(CancellationException::class.java) {
            marketThumbnail<String>(data) { _, _ -> throw CancellationException() }
        }
        assertEquals("ok", marketThumbnail(data) { bytes, edge ->
            assertSame(data, bytes)
            assertEquals(384, edge)
            "ok"
        })
    }

    @Test fun restoringAnApkDishIsOfflineEvenIfTheCurrentDirectoryHighlightsAnotherDish() {
        val egg = food("egg").copy(name = "茶叶蛋", bundled = true, bytes = 720799)
        val newPick = food("coffee").copy(featured = true)
        val missing = setOf(egg.id, newPick.id)
        val picker = MarketPicker(MarketView(listOf(source(egg, newPick)), missing = missing))

        val restore = MarketBatch(picker.missing, setOf(egg.id))
        assertEquals(720799L, restore.bytes)
        assertEquals(0L, restore.onlineBytes)
        assertEquals(4096L, MarketBatch(picker.shown(MarketTab.BROWSE), missing).onlineBytes)
    }
}
