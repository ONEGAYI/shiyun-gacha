package com.suian.shiyungacha

import android.content.ActivityNotFoundException
import android.content.Intent
import android.widget.Toast
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.layout.*
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.net.toUri

/** 只给提示和可选入口。确认、重试、取消仍由同一份菜单预览处理。 */
@Composable
internal fun MenuPackStatus(menu: MealMenu, state: PackTransferState) {
    val library = state.library
    if (library == null) {
        if (state.loadError == null) Text("正在核对本机餐品…", color = Pantry.hint)
        else {
            PantryError("暂时打不开菜品库。可以先导入，再到资源包里重试。")
            PantryLink("查看资源包") { state.show(fromMenu = true) }
        }
        return
    }
    val status = remember(menu, library) { menu.availability(library) }
    if (status.ready) return
    PantryRule()
    var limit by remember(status) { mutableIntStateOf(5) }
    if (status.missingCount > 0) {
        Text("${status.missingCount} 道菜有外观缺失", Modifier.padding(top = 10.dp), style = ink(17, Pantry.seal))
        Text("可以先导入，缺的外观暂用菜名签。补齐并启用后会自动恢复。", Modifier.padding(top = 4.dp),
            color = Pantry.ink, fontSize = 15.sp, lineHeight = 22.sp)
        MissingSources(status.missing.take(limit))
    }
    if (status.missingPresetCount > 0) {
        Text("${status.missingPresetCount} 道菜缺少预设来源", Modifier.padding(top = 10.dp), style = ink(17, Pantry.seal))
        Text("菜名和标签照常保留。补齐后才能查看这些预设的更新。", Modifier.padding(top = 4.dp),
            color = Pantry.ink, fontSize = 15.sp, lineHeight = 22.sp)
        MissingSources(status.missingPresets.take(limit))
    }
    if (status.differentCount > 0) {
        Text("${status.differentCount} 道菜的外观可能不同，仍按本机设置显示。", Modifier.padding(top = 8.dp),
            color = Pantry.hint, fontSize = 15.sp, lineHeight = 22.sp)
        status.art.take(limit).forEach { pack -> PackAddress(pack, showName = true) }
    }
    if (status.missing.size > limit || status.missingPresets.size > limit || status.art.size > limit) {
        PantryLink("查看更多来源", Pantry.jade) { limit += 10 }
    }
    if (state.canOpenMarket && (status.missingCount > 0 || status.missingPresetCount > 0)) {
        PantryButton("去餐品市场补齐", Modifier.fillMaxWidth().padding(top = 10.dp)) {
            state.showMarket(status.missingIds)
        }
    }
    if (status.missingCount > 0 || status.missingPresetCount > 0 || status.art.isNotEmpty()) {
        PantryLink("从本机补包 · 导入或启用", Pantry.jade) { state.show(fromMenu = true) }
    }
}

@Composable
private fun MissingSources(groups: List<MissingFoods>) {
    for ((pack, items) in groups) {
        Text("${pack?.name ?: "未注明来源"} · ${items.size} 项", Modifier.padding(top = 8.dp),
            style = ink(16, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
        Text(items.joinToString("、", limit = 4, truncated = "…") {
            if (pack == null) "${it.title}（${it.foodId}）" else it.title
        }, color = Pantry.hint, fontSize = 15.sp, maxLines = 3, overflow = TextOverflow.Ellipsis)
        if (pack != null) PackAddress(pack)
    }
}

@Composable
internal fun PackAddress(pack: MenuPackHint, showName: Boolean = false) {
    val title = if (showName) "${pack.name} · " else ""
    Text("$title${pack.id} · ${pack.version}", color = Pantry.hint, fontSize = 14.sp)
    val url = pack.homepage ?: return
    val activity = LocalActivity.current ?: return
    var expanded by remember(pack) { mutableStateOf(false) }
    if (!expanded) {
        PantryLink("查看作者地址") { expanded = true }
        return
    }
    Text(url, color = Pantry.ink, fontSize = 15.sp, lineHeight = 22.sp)
    Row {
        PantryLink("收起", Pantry.hint) { expanded = false }
        PantryLink("用浏览器打开") {
            val intent = Intent(Intent.ACTION_VIEW, url.toUri()).addCategory(Intent.CATEGORY_BROWSABLE)
            try {
                activity.startActivity(intent)
            } catch (_: ActivityNotFoundException) {
                Toast.makeText(activity, "没有可用的浏览器", Toast.LENGTH_SHORT).show()
            } catch (_: SecurityException) {
                Toast.makeText(activity, "无法打开网页，请从本机补包", Toast.LENGTH_SHORT).show()
            }
        }
    }
}
