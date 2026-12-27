package com.suian.shiyungacha

import android.graphics.BitmapFactory
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.IOException

/** 整次编辑共用一份缩略图；勾选、滚动、往返菜品库不再解码。 */
@Composable
internal fun rememberDishPreviews(catalog: List<Food>): Map<String, ImageBitmap> {
    val models = rememberModelPreviews(catalog)
    return remember(catalog, models) {
        buildMap { for (food in catalog) models[food.key]?.let { put(food.title, it) } }
    }
}

/** 新菜单以模型键查图；旧入口仍按旧协议取得以标题为键的映射。 */
@Composable
internal fun rememberModelPreviews(catalog: List<Food>): Map<String, ImageBitmap> {
    if (catalog.isEmpty()) return emptyMap()
    val assets = LocalContext.current.assets
    val images by produceState(emptyMap<String, ImageBitmap>(), assets, catalog) {
        value = withContext(Dispatchers.IO) {
            buildMap {
                for (food in catalog) {
                    val bitmap = try {
                        assets.open("feast/catalog/${food.key}.png").use { BitmapFactory.decodeStream(it) }
                    } catch (_: IOException) {
                        null // 个别缩略图缺失时仍可按菜名选。
                    }
                    if (bitmap != null) put(food.key, bitmap.asImageBitmap())
                }
            }
        }
    }
    return images
}

@Composable
internal fun DishActions(hasCatalog: Boolean, pick: () -> Unit, write: () -> Unit) {
    val shape = RoundedCornerShape(14.dp)
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        if (hasCatalog) {
            Box(Modifier.weight(1f).heightIn(min = 52.dp).clip(shape)
                .background(Night).border(1.dp, Ochre, shape)
                .clickable(role = Role.Button, onClick = pick), contentAlignment = Alignment.Center) {
                Text("从菜品库选", style = ink(19, Gold))
            }
        }
        Row(Modifier.weight(1f).heightIn(min = 52.dp).clip(shape)
            .background(Paper).border(1.dp, Ochre, shape)
            .clickable(role = Role.Button, onClick = write),
            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
            Mark(Symbol.Pen, Ochre, 20.dp)
            Spacer(Modifier.width(6.dp))
            Text("手写菜名", style = ink(19))
        }
    }
}

@Composable
internal fun DishPicker(
    pool: Pool, catalog: List<Food>, previews: Map<String, ImageBitmap>,
    cancel: () -> Unit, accept: (Pool) -> Unit,
) {
    val saver = remember(pool) {
        listSaver<DishPicks, String>(save = { it.names }, restore = { DishPicks(pool, it) })
    }
    var picks by rememberSaveable(pool, stateSaver = saver) { mutableStateOf(DishPicks(pool)) }
    Sheet("菜品库", cancel, {
        SheetActions(cancel, "加入所选", picks.names.isNotEmpty()) { accept(picks.confirm()) }
    }, tally = "已选 ${picks.names.size} 道") {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val columns = if (maxWidth >= 408.dp) 3 else 2
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                catalog.chunked(columns).forEach { row ->
                    Row(Modifier.fillMaxWidth().height(IntrinsicSize.Max),
                        horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        row.forEach { food ->
                            val title = food.title
                            DishChoice(Modifier.weight(1f).fillMaxHeight(), title, previews[title],
                                title in pool.dishes, title in picks.names) { picks = picks.toggle(title) }
                        }
                        repeat(columns - row.size) { Spacer(Modifier.weight(1f)) }
                    }
                }
            }
        }
    }
}

@Composable
private fun DishChoice(
    modifier: Modifier, title: String, preview: ImageBitmap?,
    added: Boolean, checked: Boolean, toggle: () -> Unit,
) {
    val shape = RoundedCornerShape(16.dp)
    Column(modifier.clip(shape)
        .background(if (checked) Gold else Paper)
        .border(if (checked) 2.dp else 1.dp, if (checked) Vermilion else Rule, shape)
        .toggleable(value = checked, enabled = !added, role = Role.Checkbox) { toggle() }
        .semantics { if (added) stateDescription = "已添加" }
        .padding(top = 5.dp, bottom = 10.dp),
        horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.align(Alignment.End).padding(end = 7.dp).heightIn(min = 26.dp),
            contentAlignment = Alignment.Center) {
            when {
                added -> Text("已添加", Modifier.clip(CircleShape).background(Night)
                    .padding(horizontal = 7.dp, vertical = 2.dp).clearAndSetSemantics {},
                    style = ink(14, Gold))
                checked -> Mark(Symbol.Check, Paper, 26.dp)
                else -> Box(Modifier.size(23.dp).border(1.5.dp, Ochre, CircleShape))
            }
        }
        Box(Modifier.size(114.dp, 90.dp)) {
            if (preview != null) Image(preview, null, Modifier.fillMaxSize())
        }
        Text(title, Modifier.padding(horizontal = 4.dp), textAlign = TextAlign.Center,
            style = ink(17, if (checked) Vermilion else Ink))
    }
}
