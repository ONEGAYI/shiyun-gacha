package com.suian.shiyungacha

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp

@Composable
internal fun ColumnScope.MarketBrowser(
    picker: MarketPicker, actions: MarketActions, missingOnly: Boolean, typing: Boolean,
    selecting: Boolean, select: (Boolean) -> Unit, manage: () -> Unit,
) {
    var tab by rememberSaveable { mutableStateOf(if (missingOnly) MarketTab.MISSING else MarketTab.BROWSE) }
    var query by rememberSaveable { mutableStateOf("") }
    var theme by rememberSaveable { mutableStateOf<String?>(null) }
    var category by rememberSaveable { mutableStateOf<String?>(null) }
    var namespace by rememberSaveable { mutableStateOf<String?>(null) }
    var filters by remember { mutableStateOf(false) }
    var detail by remember(picker) { mutableStateOf<MarketRow?>(null) }
    var review by remember(picker) { mutableStateOf<MarketBatch?>(null) }
    val focus = LocalFocusManager.current

    fun clear() {
        query = ""
        category = null
        theme = null
        namespace = null
        focus.clearFocus()
    }
    fun single(row: MarketRow) {
        focus.clearFocus()
        review = MarketBatch(listOf(row), setOf(row.id))
    }

    val all = remember(picker, tab) { picker.shown(tab) }
    val themes = remember(all) { all.mapNotNull { it.item?.theme }.distinct() }
    val filterCount = listOfNotNull(namespace, category).size
    val filtered = all.isNotEmpty() && (query.isNotBlank() || theme != null || filterCount > 0)
    val spotlight = tab == MarketTab.BROWSE && !filtered
    val shown = remember(picker, tab, query, theme, category, namespace) {
        // 首屏精选单独成栏，下面先露出精选以外的餐品。
        if (spotlight) all.sortedBy { it.item?.featured == true }
        else picker.shown(tab, query, theme, namespace, category)
    }
    val offers = remember(shown) { shown.filter { it.offer != null } }
    val ids = remember(offers) { offers.mapTo(linkedSetOf()) { it.id } }
    var selected by remember(selecting, shown) { mutableStateOf(emptySet<String>()) }
    val batch = remember(shown, selected) { MarketBatch(shown, selected) }
    val rows = if (selecting) offers else shown
    val scroll = key(tab, query, theme, category, namespace, selecting) { rememberLazyListState() }
    if (!selecting) {
        if (!missingOnly && !typing) {
            MarketTabs(tab, picker.installed.size, picker.updates.size) { next ->
                if (tab != next) { tab = next; clear() }
            }
        }
        if (all.isNotEmpty()) {
            Row(Modifier.fillMaxWidth().padding(start = 14.dp, end = 8.dp, top = 6.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                PickerSearch(query, { query = it }, { focus.clearFocus() }, Modifier.weight(1f))
                PantryLink(if (filterCount == 0) "筛选" else "筛选 $filterCount",
                    if (filterCount == 0) Pantry.jade else Pantry.seal) {
                    focus.clearFocus()
                    filters = true
                }
            }
            if (!typing && (themes.size > 1 || theme != null)) {
                MarketThemes(themes, theme) { theme = it }
            }
        }
    }

    if (selecting) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(theme ?: if (missingOnly) "可补齐" else "可安装或更新", Modifier.weight(1f),
                style = ink(17, Pantry.ink), maxLines = 1, overflow = TextOverflow.Ellipsis)
            PantryLink(if (selected == ids) "取消全选" else "全选 ${ids.size} 道", Pantry.jade) {
                selected = if (selected == ids) emptySet() else ids
            }
        }
    }
    LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = scroll,
        contentPadding = PaddingValues(bottom = 12.dp)) {
        if (!selecting) {
            if (spotlight && !typing) {
                val featured = shown.filter { it.item?.featured == true }
                if (featured.isNotEmpty()) item(key = "featured") {
                    MarketFeatured(featured, actions) { detail = it }
                }
            }
            if (rows.isNotEmpty()) item(key = "count") {
                val label = when {
                    filtered -> "找到"
                    missingOnly -> "还缺"
                    tab == MarketTab.INSTALLED -> "已安装"
                    tab == MarketTab.UPDATES -> "可更新"
                    else -> "全部餐品"
                }
                Row(Modifier.fillMaxWidth().padding(start = 15.dp, end = 8.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    Text("$label · ${rows.size} 道", Modifier.weight(1f).semantics { heading() },
                        style = ink(17, Pantry.ink), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    if (filtered) PantryLink("清空", Pantry.hint, ::clear)
                    if (offers.isNotEmpty()) {
                        val shortcut = when {
                            tab == MarketTab.UPDATES -> if (filtered) "更新所列" else "全部更新"
                            theme != null && tab == MarketTab.INSTALLED -> "批量更新"
                            theme != null && !missingOnly -> "批量安装"
                            else -> null
                        }
                        if (shortcut != null) PantryLink(shortcut) {
                            focus.clearFocus()
                            review = MarketBatch(shown, ids)
                        }
                        PantryLink("多选", Pantry.jade) { focus.clearFocus(); select(true) }
                    }
                }
            }
            if (missingOnly && rows.isNotEmpty()) item(key = "missing") {
                SettingNote("只补所选餐品。暂不补齐，也能用菜名签抽取。",
                    Modifier.padding(horizontal = 15.dp).padding(bottom = 10.dp))
            }
        }
        if (rows.isEmpty()) item(key = "empty") {
            val title = when {
                filtered -> "没有符合条件的餐品"
                missingOnly -> "餐品已补齐"
                tab == MarketTab.UPDATES -> "当前目录没有可更新的餐品"
                tab == MarketTab.INSTALLED -> "还没有安装餐品"
                else -> "还没有可浏览的目录"
            }
            Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 24.dp),
                horizontalAlignment = Alignment.CenterHorizontally) {
                Text(title, style = ink(18, Pantry.jade))
                when {
                    filtered -> PantryLink("清空筛选", action = ::clear)
                    missingOnly -> PantryLink("返回菜单", action = actions::close)
                    tab == MarketTab.INSTALLED -> PantryLink("逛市场") { tab = MarketTab.BROWSE }
                    else -> PantryLink("管理来源", action = manage)
                }
            }
        }
        items(rows, key = { it.id }) { row ->
            MarketCard(row, actions, missingOnly, if (selecting) row.id in selected else null,
                details = { focus.clearFocus(); detail = row },
                choose = {
                    if (selecting) selected = if (row.id in selected) selected - row.id else selected + row.id
                    else single(row)
                })
        }
    }
    if (selecting) {
        PantryRule()
        Row(Modifier.fillMaxWidth().padding(14.dp, 10.dp), verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Column(Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite }) {
                Text("已选 ${batch.items.size} 道", style = ink(17, Pantry.ink))
                SettingNote("共 ${marketSize(batch.bytes)}")
            }
            PantryButton("核对清单", Modifier.weight(1f), primary = true,
                enabled = batch.items.isNotEmpty()) { review = batch }
        }
    }

    if (filters) MarketFilters(all, category, namespace, { filters = false }) { foodGroup, origin ->
        category = foodGroup
        namespace = origin
        filters = false
    }
    val pending = review
    if (pending != null) {
        MarketReview(pending, missingOnly, { review = null }) {
            detail = null
            review = null
            actions.install(pending.items)
        }
    } else detail?.let { row ->
        MarketDetails(row, actions, missingOnly, { detail = null }, { single(row) }) { change ->
            detail = null
            actions.edit(row.id, change)
        }
    }
}
