package com.suian.shiyungacha

import android.content.ActivityNotFoundException
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts.PickVisualMedia
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

private enum class DishPage { FORM, LOOKS, PRESET }

@Composable
internal fun PantryWriting(
    draft: EditBasket, change: (EditBasket) -> Unit, home: HomeControl, hasUpdates: Boolean,
    close: () -> Unit, accept: (EditBasket, Boolean) -> Unit,
) {
    val library = LocalPackLibrary.current
    val input = remember(draft) { draft.dishInput() }
    var page by rememberSaveable { mutableStateOf(DishPage.FORM) }
    var variantId by rememberSaveable { mutableStateOf<String?>(null) }
    val variant = input.dish.variants.find { it.id == variantId }
    var updates by rememberSaveable { mutableStateOf(false) }
    var managingTags by rememberSaveable { mutableStateOf(false) }
    var message by rememberSaveable { mutableStateOf("") }
    var photoError by rememberSaveable { mutableStateOf("") }
    var busy by remember { mutableStateOf(false) }
    val scroll = rememberScrollState()
    val scope = rememberCoroutineScope()
    val context = LocalContext.current.applicationContext
    val latest by rememberUpdatedState(draft)
    val packs by rememberUpdatedState(library)
    fun back() {
        if (busy) return
        if (page != DishPage.FORM) {
            page = DishPage.FORM
            return
        }
        // 只看了一眼就返回，不留下空编辑；连续加菜后恢复先前未完成的输入。
        if (!draft.hasInput || input.matchesSaved(draft.menu)) {
            val cleared = draft.clearInput()
            if (cleared != draft) change(cleared)
        }
        close()
    }
    fun finishChoice(next: EditBasket, notice: String = "") {
        change(next)
        message = notice
        page = DishPage.FORM
        if (variantId == null) scope.launch { scroll.scrollTo(0) }
    }
    fun chooseLook() {
        photoError = ""
        page = DishPage.LOOKS
    }
    val launcher = rememberLauncherForActivityResult(PickVisualMedia()) { uri ->
        // 取消选图不清空原照片。按 ID 写入，不用行号，也不把已删除规格的照片写到单品上。
        val target = variantId
        if (uri != null) scope.launch {
            busy = true
            try {
                val saved = withContext(Dispatchers.IO) { DishPhoto.copyFrom(context, uri) }
                finishChoice(if (target == null) latest.useCard(packs, saved)
                    else latest.setVariantAppearance(target, VariantAppearance(photo = saved)))
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                photoError = "照片没能保存，试试另一张"
            } finally {
                busy = false
            }
        }
    }
    val title = when (page) {
        DishPage.LOOKS -> if (variantId == null) "换外观" else "换规格外观"
        DishPage.PRESET -> "套用预设"
        DishPage.FORM -> if (draft.editingId == null) "添加菜品" else "编辑菜品"
    }
    Dialog(::back, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        BoxWithConstraints(Modifier.fillMaxSize().background(Pantry.jade).safeDrawingPadding().imePadding()
            .background(Pantry.paper).semantics { paneTitle = title }, contentAlignment = Alignment.TopCenter) {
            val short = maxHeight < 240.dp
            Column(Modifier.widthIn(max = 560.dp).fillMaxSize()) {
                if (!short) DishRoof(title, ::back, hasUpdates,
                    if (page == DishPage.FORM) ({ updates = true }) else null)
                when (page) {
                    DishPage.FORM -> DishForm(draft, input, scroll, message, short,
                        change = { message = ""; change(it) },
                        choose = ::chooseLook,
                        editVariant = { variantId = it },
                        preset = { page = DishPage.PRESET },
                        manage = { managingTags = true },
                        cancel = { change(draft.clearInput()); close() },
                        finish = ::back,
                        accept = { next, more ->
                            if (more) {
                                message = "已加入「${draft.writing.trim()}」"
                                scope.launch { scroll.scrollTo(0) }
                            }
                            accept(next, more)
                        })
                    DishPage.LOOKS -> DishAppearancePicker(input, busy, photoError, variant,
                        inherit = { variant?.let { finishChoice(draft.setVariantAppearance(it.id, null)) } },
                        select = { id, fill ->
                            finishChoice(if (variant == null) draft.useAppearance(id, library, fill)
                                else draft.useVariantModel(variant.id, id, library))
                        },
                        sign = {
                            finishChoice(if (variant == null) draft.useCard(library)
                                else draft.setVariantAppearance(variant.id, VariantAppearance()))
                        },
                        photo = {
                            photoError = ""
                            try {
                                launcher.launch(PickVisualMediaRequest(PickVisualMedia.ImageOnly))
                            } catch (_: ActivityNotFoundException) {
                                photoError = "这台手机无法选图，仍可用菜名签"
                            }
                        })
                    DishPage.PRESET -> DishPresetPicker(draft, ::back) { fields ->
                        finishChoice(draft.applyDishPreset(library, fields), "已套用 ${fields.size} 项预设")
                    }
                }
            }
        }
        if (page == DishPage.FORM && variant != null) {
            DishVariantEditor(draft, input, variant, change, ::chooseLook,
                manage = { managingTags = true }, close = { variantId = null })
        }
        if (updates) DishUpdates(home, library) { updates = false }
        if (managingTags) TagManager(home) { managingTags = false }
    }
}

@Composable
private fun DishRoof(title: String, back: () -> Unit, pending: Boolean, updates: (() -> Unit)?) {
    Box(Modifier.fillMaxWidth().background(Pantry.jade), contentAlignment = Alignment.Center) {
        Image(painterResource(R.drawable.pantry_river), null, Modifier.matchParentSize(),
            contentScale = ContentScale.FillBounds)
        Row(Modifier.fillMaxWidth().heightIn(min = 62.dp).padding(horizontal = 8.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) {
                Row(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = back)
                    .padding(horizontal = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.rotate(90f)) { Mark(Symbol.Down, Pantry.gilt, 19.dp) }
                    Text(if (updates == null) "返回" else "菜单", fontSize = 15.sp, color = Pantry.gilt)
                }
            }
            Text(title, Modifier.semantics { heading() }, style = ink(21, Pantry.gilt), letterSpacing = 2.sp)
            Text("食\n运", Modifier.padding(start = 6.dp).background(Pantry.red, RoundedCornerShape(3.dp))
                .padding(3.dp, 2.dp).clearAndSetSemantics {}, style = ink(10, Pantry.gilt), lineHeight = 11.sp)
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterEnd) {
                if (updates != null) PantryUpdateBell(pending, updates)
            }
        }
    }
}

@Composable
private fun ColumnScope.DishForm(
    draft: EditBasket, input: DishInput, scroll: ScrollState, message: String, short: Boolean,
    change: (EditBasket) -> Unit, choose: () -> Unit, editVariant: (String) -> Unit,
    preset: () -> Unit, manage: () -> Unit,
    cancel: () -> Unit, finish: () -> Unit, accept: (EditBasket, Boolean) -> Unit,
) {
    val library = LocalPackLibrary.current
    val food = library.foods[input.dish.foodId]
    val editing = draft.editingId != null
    val complete = !draft.hasInput && message.isNotEmpty()
    var attempted by rememberSaveable(input.copied, draft.editingId) { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    val field = remember { FocusRequester() }
    val name = draft.writing.singleLineName().trim()
    val duplicate = name.hasVisibleName() && draft.menu.hasDishName(name, draft.editingId)
    val issue = when {
        duplicate -> "菜单里已有「$name」，换个菜名吧"
        attempted && !name.hasVisibleName() -> "请填一个菜名"
        else -> null
    }
    val formError = remember(input, draft.menu) { input.formError(draft.menu) }
    val canSubmit = !duplicate && formError == null
    fun submit(more: Boolean) {
        if (complete && !more) return finish()
        val next = draft.acceptDish(library, another = more)
        if (next == null) {
            attempted = true
            if (duplicate || !name.hasVisibleName()) field.requestFocus() else focus.clearFocus()
            return
        }
        attempted = false
        focus.clearFocus()
        accept(next, more)
    }
    Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(scroll)) {
        DishAppearanceHero(input.dish, choose)
        Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp).padding(top = 6.dp, bottom = 16.dp)) {
            if (message.isNotEmpty()) Text(message, Modifier.fillMaxWidth().padding(top = 6.dp)
                .background(Color(0xffe2efe4), RoundedCornerShape(9.dp)).padding(10.dp)
                .semantics { liveRegion = LiveRegionMode.Polite }, color = Pantry.jade, fontSize = 14.sp)
            Row(Modifier.fillMaxWidth().heightIn(min = 46.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("菜名", style = ink(16, Pantry.ink))
                Spacer(Modifier.width(16.dp))
                if (food != null) {
                    Row(Modifier.weight(1f).heightIn(min = 48.dp).clickable(role = Role.Button, onClick = preset),
                        horizontalArrangement = Arrangement.End, verticalAlignment = Alignment.CenterVertically) {
                        Mark(Symbol.Journal, Pantry.jade, 18.dp)
                        Text(" 套用", color = Pantry.jade, fontSize = 14.sp)
                        Text(food.name, Modifier.weight(1f, fill = false), maxLines = 1, overflow = TextOverflow.Ellipsis,
                            color = Pantry.jade, fontSize = 14.sp)
                        Text("预设", color = Pantry.jade, fontSize = 14.sp)
                    }
                }
            }
            DishName(draft.writing, field, input.copied, issue, { change(draft.typeDishName(it)) }) { submit(false) }
            if (issue != null) PantryError(issue)
            Spacer(Modifier.height(6.dp))
            DishPriceAndVariants(draft, input, change) { id -> focus.clearFocus(); editVariant(id) }
            if (formError != null) PantryError(formError)
            if (input.dish.variants.isNotEmpty()) {
                Text("公共标签", Modifier.padding(top = 12.dp, bottom = 8.dp).semantics { heading() },
                    style = ink(16, Pantry.ink))
            } else Spacer(Modifier.height(6.dp))
            DishTagFields(draft, change, manage)
        }
    }
    if (!short) {
        PantryRule()
        Row(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 12.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            PantryLink("取消", action = cancel)
            if (editing) PantryButton("复制为新菜", Modifier.weight(1f)) { change(draft.copyDish(input)) }
            else PantryButton("再添一道", Modifier.weight(1f), enabled = canSubmit) { submit(true) }
            val label = when {
                editing -> "保存修改"
                complete -> "完成"
                else -> "加入菜单"
            }
            PantryButton(label, Modifier.weight(1.35f), primary = true, enabled = canSubmit) { submit(false) }
        }
    }
}

@Composable
private fun DishName(
    name: String, focus: FocusRequester, copied: Boolean, issue: String?,
    update: (String) -> Unit, done: () -> Unit,
) {
    var value by remember(copied) { mutableStateOf(TextFieldValue(name, TextRange(if (copied) 0 else name.length, name.length))) }
    val shown = if (value.text == name) value else TextFieldValue(name, TextRange(name.length))
    val border = RoundedCornerShape(11.dp)
    Row(Modifier.fillMaxWidth().background(Color(0xfffffefa), border)
        .border(1.dp, if (issue == null) Pantry.edge else Pantry.red, border),
        verticalAlignment = Alignment.CenterVertically) {
        BasicTextField(shown, { next ->
            value = next
            if (next.text != name) update(next.text)
        }, singleLine = true, textStyle = ink(19, Pantry.ink), cursorBrush = SolidColor(Pantry.seal),
            modifier = Modifier.weight(1f).heightIn(min = 50.dp).focusRequester(focus)
                .semantics { contentDescription = "菜名"; if (issue != null) error(issue) }
                .padding(start = 13.dp, top = 10.dp, bottom = 10.dp),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { done() }),
            decorationBox = { text ->
                Box(contentAlignment = Alignment.CenterStart) {
                    if (name.isEmpty()) Text("比如，巷口的豆腐脑", fontSize = 15.sp, color = Pantry.hint)
                    text()
                }
            })
        Box(Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button) {
            value = TextFieldValue(name, TextRange(0, name.length))
            focus.requestFocus()
        }.semantics { contentDescription = "修改菜名" }, contentAlignment = Alignment.Center) {
            Mark(Symbol.Pen, Pantry.hint, 19.dp)
        }
    }
    LaunchedEffect(copied) { if (copied) focus.requestFocus() }
}
