package com.suian.shiyungacha

import android.graphics.Bitmap
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.withContext

internal val MarketRow.title get() = item?.name ?: local?.name ?: id.substringAfter(":food/")
internal val MarketRow.origin: String
    get() {
        val name = source?.name ?: local?.sourceName ?: return "@$namespace"
        return when {
            source?.official == true -> "食运官方"
            source?.builtIn == true -> if (source.offline) "食运 · 本机 ZIP" else "食运 · 自选地址"
            else -> "@$namespace · $name"
        }
    }

// 列表、详情、来源预览只观察自己的格子；详情读图成功后，同图的字牌也能立即换成图片。
// 仅在主线程登记和淘汰，离屏后仍持有图片的组件可以继续显示，不主动 recycle。
internal class MarketPictures<T : Any>(private val budget: Int, private val bytes: (T) -> Int) {
    private val recent = LinkedHashMap<Pair<Any, String>, Slot>(16, .75f, true)
    private var used = 0

    inner class Slot(private val key: Pair<Any, String>) {
        var value by mutableStateOf<T?>(null)
            private set

        fun show(image: T) {
            if (value != null) return
            value = image
            if (recent[key] !== this) return
            used += bytes(image)
            trim()
        }
    }

    fun slot(source: MarketSource, hash: String): Slot {
        val key = source.previewScope to hash
        return recent.getOrPut(key) { Slot(key) }.also { trim() }
    }

    private fun trim() {
        // 失败或取消时格子还没有图片，额外限制空格子的个数。
        while (used > budget || recent.size > 64) {
            val first = recent.values.iterator()
            first.next().value?.let { used -= bytes(it) }
            first.remove()
        }
    }
}

private val marketPictures = MarketPictures<Bitmap>(4 * 1024 * 1024) { it.allocationByteCount }

@Composable
internal fun MarketPhoto(
    source: MarketSource?, item: MarketItem?, title: String, actions: MarketActions, modifier: Modifier,
) {
    val slot = remember(source?.previewScope, item?.previewSha256) {
        if (source == null || item == null) null else marketPictures.slot(source, item.previewSha256)
    }
    LaunchedEffect(slot) {
        if (source != null && item != null && slot != null && slot.value == null) {
            val bytes = actions.preview(source, item) ?: return@LaunchedEffect
            withContext(PackImage.previewWorker) {
                if (slot.value == null) marketThumbnail(bytes, PackImage::decode) else null
            }?.let(slot::show)
        }
    }
    Box(modifier.clip(RoundedCornerShape(13.dp)).background(Pantry.soft),
        contentAlignment = Alignment.Center) {
        val bitmap = slot?.value
        if (bitmap != null) {
            Image(remember(bitmap) { bitmap.asImageBitmap() }, null, Modifier.matchParentSize(), contentScale = ContentScale.Fit)
        } else {
            Text(title.take(2), Modifier.clearAndSetSemantics {}, style = ink(21, Pantry.hint),
                maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
internal fun MarketFeatured(rows: List<MarketRow>, actions: MarketActions, details: (MarketRow) -> Unit) {
    Row(Modifier.fillMaxWidth().background(Brush.horizontalGradient(listOf(Pantry.soft, Pantry.paper)))
        .padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("精\n选", Modifier.padding(start = 14.dp, end = 8.dp)
            .background(Pantry.seal, RoundedCornerShape(5.dp)).padding(horizontal = 5.dp, vertical = 7.dp)
            .clearAndSetSemantics { heading(); contentDescription = "精选" }, style = ink(16, Pantry.gilt),
            lineHeight = 20.sp)
        LazyRow(Modifier.weight(1f), contentPadding = PaddingValues(end = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            items(rows, key = { it.id }) { row ->
                Column(Modifier.width(94.dp).clip(RoundedCornerShape(13.dp))
                    .clickable(role = Role.Button, onClickLabel = "查看餐品") { details(row) },
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    MarketPhoto(row.source, row.item, row.title, actions, Modifier.size(94.dp, 74.dp))
                    Text(row.title, Modifier.padding(top = 4.dp), style = ink(15, Pantry.ink),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}

@Composable
internal fun MarketCard(
    row: MarketRow, actions: MarketActions, missingOnly: Boolean, checked: Boolean?,
    details: () -> Unit, choose: () -> Unit,
) {
    val item = row.item
    val local = row.local
    val offer = row.offer
    val note = when {
        missingOnly -> row.id
        offer != null && local != null -> "${local.version} → ${offer.version}"
        local != null && item == null -> "本机 ${local.version} · 目录未收录"
        local != null && row.source?.subscriptionId != local.subscriptionId -> "来源与本机不符"
        item?.compatible == false -> "请升级应用"
        local != null -> "本机 ${local.version}"
        else -> item?.theme.orEmpty()
    }
    val category = item?.categories?.firstOrNull()
    val label = when {
        item == null && local == null -> "未收录 · ${row.origin}"
        category != null -> "$category · ${row.origin}"
        else -> row.origin
    }
    val select = if (checked != null)
        Modifier.toggleable(checked, role = Role.Checkbox) { choose() }
    else Modifier.clickable(role = Role.Button, onClickLabel = "查看餐品详情", onClick = details)
    Column(Modifier.fillMaxWidth().then(select).padding(horizontal = 14.dp)) {
        Row(Modifier.fillMaxWidth().padding(vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            MarketPhoto(row.source, item, row.title, actions, Modifier.size(84.dp, 72.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(row.title, style = ink(18, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text(label, color = Pantry.hint, fontSize = 14.sp, lineHeight = 20.sp,
                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(note, color = if (local != null && !local.enabled) Pantry.seal else Pantry.hint,
                    fontSize = 14.sp, lineHeight = 19.sp, maxLines = if (missingOnly) 3 else 1,
                    overflow = TextOverflow.Ellipsis)
            }
            if (offer != null) {
                val action = when {
                    local != null -> "更新"
                    row.offline -> "安装"
                    else -> "下载"
                }
                val button = if (checked == null) Modifier.clip(RoundedCornerShape(12.dp))
                    .clickable(role = Role.Button, onClickLabel = "$action${row.title}", onClick = choose)
                else Modifier
                Column(button.widthIn(min = 66.dp).heightIn(min = 52.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(4.dp, Alignment.CenterVertically)) {
                    if (checked != null) {
                        if (checked) Mark(Symbol.Check, Pantry.gilt, 25.dp)
                        else Box(Modifier.size(22.dp).border(2.dp, Pantry.hint, CircleShape))
                    } else {
                        val update = local != null
                        Text(action, Modifier.background(if (update) Pantry.red else Pantry.jade, CircleShape)
                            .padding(horizontal = 15.dp, vertical = 6.dp), style = ink(15, Pantry.gilt))
                    }
                    Text(marketSize(offer.bytes), color = Pantry.hint, fontSize = 14.sp)
                }
            } else {
                val state = when {
                    local != null -> if (local.enabled) "已安装" else "已停用"
                    item == null -> "缺来源"
                    else -> "不兼容"
                }
                Text(state, color = if (local?.enabled == true) Pantry.jade else Pantry.seal, fontSize = 14.sp)
                Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 12.dp) }
            }
        }
        PantryRule()
    }
}
