package com.suian.shiyungacha

import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun MarketDetails(
    row: MarketRow, actions: MarketActions, missingOnly: Boolean, close: () -> Unit,
    install: () -> Unit, edit: (MarketEdit) -> Unit,
) {
    var pending by remember { mutableStateOf<MarketEdit?>(null) }
    val item = row.item
    val local = row.local
    val source = row.source
    val change = pending
    if (change != null && local != null) {
        MarketEditReview(local, change, { pending = null }) { edit(change) }
        return
    }
    Sheet("餐品详情", close, {
        val primary = when {
            row.offer != null && local != null -> "更新到 ${row.offer.version}"
            row.offer != null && row.offline -> "从本机安装"
            row.offer != null -> "下载餐品"
            local?.enabled == false -> "启用餐品"
            else -> null
        }
        if (primary == null) PantryButton("返回列表", Modifier.fillMaxWidth(), action = close)
        else SheetActions(close, primary) {
            if (row.offer != null) install() else pending = MarketEdit.ENABLE
        }
    }) {
        MarketPhoto(source, item, row.title, actions, Modifier.align(Alignment.CenterHorizontally)
            .widthIn(max = 208.dp).fillMaxWidth().aspectRatio(1.26f))
        Text(row.title, Modifier.padding(top = 12.dp).semantics { heading() }, style = ink(22, Pantry.ink))
        Text(row.origin, Modifier.padding(top = 4.dp), color = Pantry.jade, fontSize = 15.sp)
        SettingNote(row.id, Modifier.padding(top = 4.dp, bottom = 8.dp))
        if (item != null && source != null) {
            val tags = (listOf(item.theme) + item.categories + item.tags).distinct()
            Text(tags.joinToString(" · "), color = Pantry.ink, fontSize = 15.sp, lineHeight = 22.sp)
            if (item.description.isNotBlank()) SettingNote(item.description, Modifier.padding(top = 6.dp))
            SettingNote("作者：${source.author} · 许可：${source.license}", Modifier.padding(vertical = 6.dp))
            Text("目录 ${item.version} · ${marketSize(item.bytes)}" + if (row.offline) " · 离线" else "",
                Modifier.padding(vertical = 6.dp), style = ink(16, Pantry.jade))
            when {
                local != null && local.subscriptionId != source.subscriptionId -> PantryError("与本机餐品来源不符，不能替换。")
                !item.compatible -> PantryError("这版餐品需要更新的应用。")
                local != null && !PackSchema.meets(item.version, local.version) ->
                    SettingNote("本机版本较新，保留本机版本。")
            }
        } else {
            SettingNote(if (local != null) "当前目录没有这道菜，本机餐品仍可管理。"
                else "当前目录没有这道菜。可在「来源」添加作者的目录，或从手机导入原资源包。")
        }
        if (local != null) {
            PantryRule()
            Text("本机 ${local.version} · " + if (local.enabled) "已启用" else "已停用",
                Modifier.padding(top = 12.dp), style = ink(17, Pantry.ink))
            if (local.name != row.title || local.sourceName != source?.name)
                SettingNote("${local.name} · ${local.sourceName}")
            if (!missingOnly) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    if (local.enabled) PantryLink("停用", Pantry.jade) { pending = MarketEdit.DISABLE }
                    if (local.canRollback) PantryLink("回退上一版", Pantry.jade) { pending = MarketEdit.ROLLBACK }
                    PantryLink("移除餐品") { pending = MarketEdit.REMOVE }
                }
            }
        }
    }
}

@Composable
private fun MarketEditReview(local: MarketInstalled, change: MarketEdit, cancel: () -> Unit, confirm: () -> Unit) {
    val (action, note) = when (change) {
        MarketEdit.ENABLE -> "启用" to "使用已安装的版本，不会替你把新菜加入菜单。"
        MarketEdit.DISABLE -> "停用" to "餐品留在本机，随时可再启用。缺外观时仍可用菜名签抽取。"
        MarketEdit.REMOVE -> "移除" to "从本机移除这道餐品及其回退版本。菜单和食记保留，缺外观时用菜名签抽取。"
        MarketEdit.ROLLBACK -> "回退" to "只把这道餐品恢复到上一版，保留菜单里的菜名和标签。"
    }
    Sheet("${action}这道餐品？", cancel, { SheetActions(cancel, "确认$action", confirm = confirm) }) {
        Text(local.name, style = ink(20, Pantry.ink))
        SettingNote("${local.sourceName} · ${local.version}\n${local.id}", Modifier.padding(vertical = 8.dp))
        Text(note, color = Pantry.ink, fontSize = 16.sp, lineHeight = 23.sp)
    }
}

@Composable
internal fun MarketReview(batch: MarketBatch, missingOnly: Boolean, cancel: () -> Unit, confirm: () -> Unit) {
    val action = when {
        missingOnly -> "补齐"
        batch.newCount == 0 -> "更新"
        batch.onlineBytes == 0L -> "安装"
        else -> "下载"
    }
    var limit by remember { mutableIntStateOf(24) }
    Sheet("核对餐品", cancel, { SheetActions(cancel, "确认$action", confirm = confirm) }) {
        val summary = when {
            missingOnly -> "补齐 ${batch.items.size} 道"
            batch.updateCount == 0 -> "新装 ${batch.newCount} 道"
            batch.newCount == 0 -> "更新 ${batch.updateCount} 道"
            else -> "新装 ${batch.newCount} 道 · 更新 ${batch.updateCount} 道"
        }
        Text(summary, style = ink(20, Pantry.ink))
        val estimate = when (batch.onlineBytes) {
            0L -> "从本机读取 ${marketSize(batch.bytes)}，无需联网。"
            batch.bytes -> "最多下载 ${marketSize(batch.bytes)}。"
            else -> "共 ${marketSize(batch.bytes)}，最多下载 ${marketSize(batch.onlineBytes)}。"
        }
        Text(estimate, Modifier.padding(top = 6.dp), color = Pantry.seal, fontSize = 15.sp)
        SettingNote(when {
            missingOnly -> "只补下面的缺项，保留菜单里的菜名和设置。"
            batch.newCount == 0 -> "只更新餐品，不改菜单里的菜名和标签。"
            else -> "新菜先装进菜品库，回菜单勾选并保存后才会抽到。"
        }, Modifier.padding(vertical = 10.dp))
        batch.rows.take(limit).forEach { row ->
            val offer = requireNotNull(row.offer)
            val version = row.local?.let { "${it.version} → " }.orEmpty() + offer.version
            PantryRule()
            Row(Modifier.fillMaxWidth().padding(vertical = 9.dp),
                verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Column(Modifier.weight(1f)) {
                    Text(row.title, style = ink(17, Pantry.ink))
                    SettingNote("${row.origin} · $version")
                    SettingNote(row.id)
                }
                Column(horizontalAlignment = Alignment.End) {
                    Text(marketSize(offer.bytes), color = Pantry.ink, fontSize = 15.sp)
                    SettingNote(if (row.offline) "离线" else "下载")
                }
            }
        }
        if (batch.items.size > limit)
            PantryLink("继续查看 · 还剩 ${batch.items.size - limit} 道") { limit += 24 }
    }
}
