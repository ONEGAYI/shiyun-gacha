package com.suian.shiyungacha

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun MarketTabs(tab: MarketTab, installed: Int, updates: Int, open: (MarketTab) -> Unit) {
    Row(Modifier.fillMaxWidth().selectableGroup().padding(horizontal = 8.dp)) {
        for ((page, label) in listOf(MarketTab.BROWSE to "逛市场",
            MarketTab.INSTALLED to "已安装 $installed", MarketTab.UPDATES to "更新 $updates")) {
            val current = tab == page
            Box(Modifier.weight(1f).heightIn(min = 48.dp)
                .selectable(current, role = Role.Tab) { open(page) }, contentAlignment = Alignment.Center) {
                Text(label, color = if (current) Pantry.seal else Pantry.hint, fontSize = 16.sp,
                    fontWeight = if (current) FontWeight.Bold else FontWeight.Normal)
                if (current) Box(Modifier.align(Alignment.BottomCenter).padding(bottom = 3.dp)
                    .size(32.dp, 4.dp).rotate(-3f).background(Pantry.seal, RoundedCornerShape(80, 15, 60, 10)))
            }
        }
    }
}

@Composable
internal fun MarketThemes(themes: List<String>, active: String?, choose: (String?) -> Unit) {
    LazyRow(Modifier.fillMaxWidth().selectableGroup(), contentPadding = PaddingValues(horizontal = 14.dp),
        horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        item { MarketTheme("全部主题", active == null) { choose(null) } }
        items(themes) { theme ->
            MarketTheme(theme, active == theme) { choose(if (active == theme) null else theme) }
        }
    }
}

@Composable
private fun MarketTheme(label: String, selected: Boolean, choose: () -> Unit) {
    Box(Modifier.heightIn(min = 48.dp).widthIn(max = 200.dp).selectable(selected, role = Role.Tab,
        onClick = choose), contentAlignment = Alignment.Center) {
        Text(label, Modifier.background(if (selected) Pantry.jade else Pantry.soft, RoundedCornerShape(24.dp))
            .padding(horizontal = 12.dp, vertical = 6.dp),
            color = if (selected) Pantry.gilt else Pantry.ink, fontSize = 15.sp, maxLines = 1,
            overflow = TextOverflow.Ellipsis)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun MarketFilters(
    rows: List<MarketRow>, category: String?, namespace: String?,
    close: () -> Unit, apply: (String?, String?) -> Unit,
) {
    var group by remember { mutableStateOf(category) }
    var origin by remember { mutableStateOf(namespace) }
    val groups = remember(rows) { rows.flatMap { it.item?.categories.orEmpty() }.distinct() }
    val origins = remember(rows) { rows.distinctBy { it.namespace } }
    Sheet("筛选餐品", close, {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            PantryLink("重置", Pantry.hint) { group = null; origin = null }
            PantryButton("应用筛选", Modifier.weight(1f), primary = true) { apply(group, origin) }
        }
    }) {
        if (groups.isNotEmpty()) {
            Text("类别", Modifier.semantics { heading() }, style = ink(17, Pantry.jade))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                PantryTag("全部", group == null) { group = null }
                groups.forEach { label ->
                    PantryTag(label, group == label) { group = if (group == label) null else label }
                }
            }
            PantryRule()
        }
        Text("餐品来源", Modifier.padding(top = 12.dp).semantics { heading() }, style = ink(17, Pantry.jade))
        Column(Modifier.fillMaxWidth().selectableGroup()) {
            OriginChoice("全部来源", null, origin == null) { origin = null }
            for (row in origins) {
                val name = row.source?.name ?: row.local?.sourceName ?: "目录未收录"
                OriginChoice(name, row.namespace, row.namespace == origin) { origin = row.namespace }
            }
        }
    }
}

@Composable
private fun OriginChoice(label: String, id: String?, selected: Boolean, choose: () -> Unit) {
    Row(Modifier.fillMaxWidth().heightIn(min = 48.dp)
        .selectable(selected, role = Role.RadioButton, onClick = choose),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        SettingRadioMark(selected)
        SettingLabel(label, id?.let { "@$it" }, Modifier.weight(1f))
    }
}
