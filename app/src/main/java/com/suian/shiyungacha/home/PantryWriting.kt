package com.suian.shiyungacha

import android.content.ActivityNotFoundException
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.*
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun PantryWriting(
    draft: EditBasket, change: (EditBasket) -> Unit, close: () -> Unit, accept: (EditBasket, Boolean) -> Unit,
) {
    val dish = remember(draft) { draft.inputDish() }
    val adding = draft.editingId == null
    val title = if (adding) "手写添菜" else "编辑菜品"
    val scroll = rememberScrollState()
    val scope = rememberCoroutineScope()
    val context = LocalContext.current.applicationContext
    var error by remember { mutableStateOf("") }
    var added by remember { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val latest by rememberUpdatedState(draft)
    val launcher = rememberLauncherForActivityResult(PickVisualMedia()) { uri ->
        // 取消系统选图不能清空原照片。异步返回时合并到最新输入，不回滚导入期间填的菜名。
        if (uri != null) scope.launch {
            busy = true
            error = ""
            try {
                val saved = withContext(Dispatchers.IO) { DishPhoto.copyFrom(context, uri) }
                change(latest.writeDish(latest.inputDish().copy(photo = saved)))
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                error = "照片没能保存，试试另一张"
            } finally {
                busy = false
            }
        }
    }
    fun submit(another: Boolean) {
        if (busy) return
        if (!another && added.isNotEmpty() && !draft.hasInput) {
            close()
            return
        }
        val next = draft.acceptDish()
        if (next == null) {
            error = "先写一个菜名"
            scope.launch { scroll.scrollTo(0) }
            return
        }
        if (another) {
            added = "已加入「${dish.name.trim()}」"
            scope.launch { scroll.scrollTo(0) }
        }
        accept(next, another)
    }
    Sheet(title, close, {
        if (error.isNotEmpty()) PantryError(error)
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            PantryLink("取消") { change(draft.clearInput()); close() }
            if (adding) PantryButton("再添一道", Modifier.weight(1f), enabled = !busy) { submit(true) }
            val finish = !adding || (added.isNotEmpty() && !draft.hasInput)
            PantryButton(if (finish) "完成" else "选入菜单", Modifier.weight(1.15f), primary = true, enabled = !busy) {
                submit(false)
            }
        }
    }, scroll) {
        PantryField("菜名", draft.writing, "比如，巷口的豆腐脑", {
            error = ""
            added = ""
            change(draft.copy(writing = it))
        }) { submit(false) }
        if (dish.isHandwritten) {
            if (added.isNotEmpty()) Text(added, Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                color = Pantry.jade, fontSize = 14.sp)
            Row(Modifier.fillMaxWidth().padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                PickerImage(dish, null, Modifier.size(52.dp, 44.dp))
                if (busy) Text("正在保存照片…", color = Pantry.hint, fontSize = 14.sp)
                else {
                    PantryLink(if (dish.photo == null) "选照片" else "换照片", color = Pantry.jade) {
                        try {
                            launcher.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly))
                        } catch (_: ActivityNotFoundException) {
                            error = "这台手机无法选图，仍可用菜名签"
                        }
                    }
                    if (dish.photo != null) PantryLink("改用菜名签") {
                        error = ""
                        change(draft.writeDish(dish.copy(photo = null)))
                    }
                }
            }
        } else {
            val library = LocalPackLibrary.current
            val food = library.foods[dish.foodId]
            if (food != null && (dish.name != food.name || dish.packName == null)) {
                PantryLink("恢复库名 · " + food.name, Pantry.jade) {
                    error = ""
                    change(draft.writeDish(dish.copy(name = food.name, packName = food.name)))
                }
            }
            library.pickerSource(dish, sameName = true)?.let { source ->
                Text(source, fontSize = 14.sp, color = Pantry.hint)
            }
            Text("改名只对这套菜单生效", color = Pantry.hint, fontSize = 14.sp)
        }
        PickerAxis.entries.forEach { axis ->
            PantryRule()
            Text(if (axis == PickerAxis.GROUP) "类别 · 可多选" else axis.label,
                Modifier.padding(top = 8.dp).semantics { heading() }, style = ink(15, Pantry.hint))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                axis.options(draft.menu.categories).forEach { (tag, label) ->
                    PantryTag(label, tag in axis.values(dish)) { change(draft.writeDish(axis.toggle(dish, tag))) }
                }
            }
        }
    }
}
