package com.suian.shiyungacha

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@Composable
internal fun PackSheet(
    page: PackPage, library: PackLibrary?, loadError: String?, close: () -> Unit,
    pick: () -> Unit, install: (PackPage.Preview) -> Unit,
) {
    when (page) {
        PackPage.ListPacks -> Sheet("资源包", close, {
            PantryButton("导入", Modifier.fillMaxWidth(), primary = true, action = pick)
        }) {
            Text("选择手机里的 .sypack 文件。菜会进菜品库，选上并保存后才能抽到。",
                Modifier.padding(bottom = 12.dp), color = Pantry.ink, fontSize = 16.sp, lineHeight = 23.sp)
            when {
                loadError != null -> PantryError(loadError)
                library == null -> Text("正在打开菜品库…", style = ink(16, Pantry.hint))
                library.packs.isNotEmpty() -> {
                    Text("已安装 · " + library.packs.size, style = ink(16, Pantry.jade))
                    library.packs.forEach { pack ->
                        PantryRule()
                        PackTitle(pack)
                        Text(pack.foods.size.toString() + " 道菜", Modifier.padding(bottom = 8.dp),
                            color = Pantry.hint, fontSize = 15.sp)
                    }
                }
            }
        }
        is PackPage.Preview -> {
            val pack = page.review.pack
            val sample = remember(pack) { PackLibrary(listOf(pack)) }
            Sheet("导入预览", close, { SheetActions(close, "确认导入") { install(page) } }) {
                PackTitle(pack)
                PantryRule()
                val count = pack.foods.size
                Text(if (count > 0) "新增 " + count + " 道菜 · 不改动菜单" else "只有素材，不新增菜品",
                    Modifier.padding(vertical = 10.dp), style = ink(17, Pantry.jade))
                pack.foods.values.forEachIndexed { index, food ->
                    Row(Modifier.fillMaxWidth().heightIn(min = 58.dp),
                        verticalAlignment = Alignment.CenterVertically) {
                        if (index < 3 && food.directory + "preview.webp" in pack.paths) {
                            val image by produceState<ImageBitmap?>(null, pack, food.id) {
                                value = withContext(Dispatchers.IO) {
                                    PackImage.preview(sample, food.id, 180)?.asImageBitmap()
                                }
                            }
                            image?.let {
                                Image(it, null, Modifier.padding(end = 10.dp).size(54.dp)
                                    .clip(RoundedCornerShape(8.dp)))
                            }
                        }
                        Column(Modifier.weight(1f)) {
                            Text(food.name, style = ink(17, Pantry.ink))
                            Text(food.id, color = Pantry.hint, fontSize = 14.sp)
                        }
                    }
                    PantryRule()
                }
            }
        }
        is PackPage.Failure -> Sheet("未能导入", close, {
            SheetActions(close, "重新选文件", confirm = pick)
        }) { PantryError(page.reason) }
        is PackPage.Reading, PackPage.Installing -> {
            val reading = page is PackPage.Reading
            Dialog(close, properties = DialogProperties(dismissOnBackPress = reading, dismissOnClickOutside = false)) {
                Column(Modifier.background(Pantry.paper, RoundedCornerShape(18.dp)).padding(22.dp),
                    horizontalAlignment = Alignment.CenterHorizontally) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        CircularProgressIndicator(Modifier.size(24.dp), color = Pantry.jade, strokeWidth = 3.dp)
                        Text(if (reading) "正在检查资源包…" else "正在安装…", style = ink(17, Pantry.ink))
                    }
                    if (reading) PantryLink("取消读取", action = close)
                }
            }
        }
        else -> Unit
    }
}

@Composable
private fun PackTitle(pack: ResourcePack) {
    val info = pack.manifest
    Text(info.name, Modifier.padding(top = 10.dp).semantics { heading() }, style = ink(21, Pantry.ink))
    Text(info.id + " · " + info.version, Modifier.padding(vertical = 3.dp), color = Pantry.seal, fontSize = 15.sp)
    Text("作者：" + info.authors.joinToString("、"), Modifier.padding(bottom = 8.dp),
        color = Pantry.hint, fontSize = 15.sp, maxLines = 3, overflow = TextOverflow.Ellipsis)
}
