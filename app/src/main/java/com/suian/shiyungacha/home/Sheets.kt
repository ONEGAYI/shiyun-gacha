package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

internal val Paper = Color(0xFFFFF0DB)
internal val Rule = Color(0x548C6335)
internal fun ink(size: Int, tone: Color = Ink) = TextStyle(color = tone, fontSize = size.sp,
    fontWeight = FontWeight.Bold, fontFamily = FontFamily.Serif)

@Composable
internal fun Sheet(
    title: String,
    close: () -> Unit,
    footer: @Composable () -> Unit,
    scroll: ScrollState = rememberScrollState(),
    tally: String? = null,
    body: @Composable ColumnScope.() -> Unit,
) {
    Dialog(close, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        BoxWithConstraints(Modifier.fillMaxSize().statusBarsPadding().displayCutoutPadding().imePadding(),
            contentAlignment = Alignment.BottomCenter) {
            val short = maxHeight < 440.dp
            // 横屏键盘可能只留下不足一行的正文空间，此时允许连同标题和按钮一起滚动。
            val scrollAll = maxHeight < 210.dp
            val gap = if (short) 4.dp else 12.dp
            Box(Modifier.matchParentSize().clickable(remember { MutableInteractionSource() },
                indication = null, onClick = close).clearAndSetSemantics {})
            Box(Modifier.padding(top = if (short) 4.dp else 16.dp)
                .widthIn(max = 520.dp).fillMaxWidth()
                .clip(RoundedCornerShape(topStart = 26.dp, topEnd = 26.dp))
                .background(Brush.linearGradient(listOf(Paper, Color(0xFFF9E6CA), Paper)))
                .pointerInput(Unit) { detectTapGestures { } }
                .semantics { paneTitle = title }) {
                Canvas(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(70.dp)) {
                    scale(size.width / 400f, size.height / 70f, Offset.Zero) {
                        for (line in 0..3) {
                            val dy = line * 6f
                            drawPath(Path().apply {
                                moveTo(0f, 14f + dy)
                                cubicTo(60f, -14f + dy, 121f, 21f + dy, 92f, 26f + dy)
                                cubicTo(78f, 45f + dy, 146f, 20f + dy, 165f, 42f + dy)
                                cubicTo(192f, 62f + dy, 216f, 25f + dy, 271f, 39f + dy)
                                cubicTo(320f, 55f + dy, 281f, 8f + dy, 329f, 20f + dy)
                                cubicTo(367f, 29f + dy, 340f, 0f + dy, 400f, 5f + dy)
                            }, Color(0x62BD8643), style = Stroke(1f))
                        }
                    }
                }
                Column(Modifier.fillMaxWidth().navigationBarsPadding()
                    .then(if (scrollAll) Modifier.verticalScroll(scroll) else Modifier)
                    .padding(horizontal = 22.dp)
                    .padding(top = if (short) 4.dp else 13.dp, bottom = if (short) 6.dp else 24.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(title, Modifier.weight(1f).semantics { heading() }, style = ink(if (short) 25 else 30))
                        if (tally != null) {
                            Text(tally, Modifier.padding(end = 6.dp).semantics { liveRegion = LiveRegionMode.Polite },
                                style = ink(17, Vermilion))
                        }
                        Box(Modifier.size(48.dp).clip(CircleShape)
                            .clickable(role = Role.Button, onClick = close)
                            .semantics { contentDescription = "关闭" }, contentAlignment = Alignment.Center) {
                            Mark(Symbol.Close, Ink, 24.dp)
                        }
                    }
                    Spacer(Modifier.height(gap))
                    val area = if (scrollAll) Modifier else Modifier.weight(1f, fill = false).verticalScroll(scroll)
                    Column(area.fillMaxWidth(), content = body)
                    Spacer(Modifier.height(gap))
                    footer()
                }
            }
        }
    }
}

@Composable
private fun Divider() {
    Box(Modifier.fillMaxWidth().height(1.dp).background(Rule))
}

@Composable
private fun FlatAction(text: String, action: () -> Unit) {
    Box(Modifier.fillMaxWidth().heightIn(min = 54.dp)
        .clickable(role = Role.Button, onClick = action), contentAlignment = Alignment.Center) {
        Text(text, style = ink(21, Vermilion))
    }
}

@Composable
internal fun SheetActions(cancel: () -> Unit, label: String, enabled: Boolean = true, confirm: () -> Unit) {
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.width(72.dp)) { FlatAction("取消", cancel) }
        Box(Modifier.weight(1f)) { LacquerButton(label, true, enabled, confirm) }
    }
}

private val Meal.symbol get() = when (this) {
    Meal.BREAKFAST -> Symbol.Sunrise
    Meal.LUNCH -> Symbol.Sun
    Meal.DINNER -> Symbol.Moon
}

@Composable
private fun Option(label: String, selected: Boolean, action: () -> Unit, scene: Meal? = null, auto: Boolean = false) {
    Row(Modifier.fillMaxWidth().heightIn(min = 62.dp)
        .selectable(selected = selected, role = Role.RadioButton, onClick = action)
        .padding(horizontal = 9.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (scene != null) {
            Mark(scene.symbol, Ochre, 35.dp)
            Spacer(Modifier.width(14.dp))
        }
        Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f, fill = false), style = ink(23))
            if (auto) Text("推荐", Modifier.padding(start = 14.dp), style = ink(16, Vermilion))
        }
        if (selected) Mark(Symbol.Check, Paper, 30.dp)
        else Box(Modifier.size(30.dp).then(if (scene == null)
            Modifier.border(1.6.dp, Ochre, CircleShape) else Modifier))
    }
}

@Composable
internal fun SelectSheet(
    book: MenuBook, page: Int, close: () -> Unit, select: (Int) -> Unit,
    add: () -> Unit,
) {
    Sheet("选择奖池", close, { FlatAction("＋ 新建奖池", add) }) {
        book.pools.forEachIndexed { index, pool ->
            Option(pool.name, index == page, { select(index) }, pool.meal)
            Divider()
        }
    }
}

@Composable
internal fun QualitySheet(value: Quality, close: () -> Unit, select: (Quality) -> Unit, report: () -> Unit) {
    Sheet("画质设置", close, { FlatAction("实测记录", report) }) {
        Quality.entries.forEach {
            Option(it.title, it == value, { select(it) }, auto = it == Quality.AUTO)
            Divider()
        }
    }
}

@Composable
internal fun PendingSheet(pool: String, close: () -> Unit, resume: () -> Unit) {
    Sheet("这餐还没选完", close, { LacquerButton("继续选餐", true, resume) }) {
        Text("「$pool」还有一餐待确认。确认或放弃这餐后，就能修改奖池和搭配。", style = ink(18, Ochre))
    }
}

@Composable
internal fun PlanSheet(plan: MealPlan, close: () -> Unit, save: (Int, List<Int>) -> Unit) {
    var preset by rememberSaveable { mutableIntStateOf(plan.selected) }
    var counts by rememberSaveable { mutableStateOf(ArrayList(plan.counts)) }
    val total = counts.sum()
    Sheet("选择搭配", close, {
        LacquerButton(if (total > 0) "确定搭配" else "至少选一份", true, total > 0) {
            save(preset, counts)
        }
    }) {
        plan.presets.indices.chunked(3).forEach { row ->
            Row(Modifier.fillMaxWidth().padding(bottom = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                row.forEach { index ->
                    val portions = plan.portions[index]
                    val selected = preset == index && counts == portions
                    val shape = RoundedCornerShape(14.dp)
                    Column(Modifier.weight(1f).clip(shape)
                        .background(if (selected) Vermilion else Paper)
                        .border(1.dp, if (selected) Vermilion else Rule, shape)
                        .selectable(selected, role = Role.RadioButton) {
                            preset = index
                            counts = ArrayList(portions)
                        }.padding(vertical = 9.dp),
                        horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(plan.presets[index], style = ink(19, if (selected) Paper else Ink))
                        Text("${portions.sum()} 份", style = ink(15, if (selected) Gold else Ochre))
                    }
                }
            }
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("这次的份数", Modifier.weight(1f), style = ink(16, Ochre))
            Text("共 $total 份", Modifier.semantics { liveRegion = LiveRegionMode.Polite },
                style = ink(18, Vermilion))
        }
        Divider()
        plan.groups.forEachIndexed { index, group ->
            val n = counts[index]
            fun adjust(delta: Int) {
                counts = ArrayList(counts).apply { set(index, (get(index) + delta).coerceAtLeast(0)) }
            }
            Row(Modifier.fillMaxWidth().heightIn(min = 60.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(group, Modifier.weight(1f), style = ink(21))
                Stepper("减少$group", "−", n > 0) { adjust(-1) }
                Box(Modifier.widthIn(min = 46.dp), contentAlignment = Alignment.Center) {
                    Text(n.toString(), style = ink(22, if (n > 0) Ink else Ochre))
                }
                Stepper("增加$group", "＋", true) { adjust(1) }
            }
            Divider()
        }
    }
}

@Composable
private fun Stepper(description: String, mark: String, enabled: Boolean, action: () -> Unit) {
    val color = if (enabled) Vermilion else Rule
    Box(Modifier.size(48.dp).clip(CircleShape)
        .clickable(enabled = enabled, role = Role.Button, onClick = action)
        .semantics { contentDescription = description }, contentAlignment = Alignment.Center) {
        Box(Modifier.size(36.dp).border(1.5.dp, color, CircleShape), contentAlignment = Alignment.Center) {
            Text(mark, Modifier.clearAndSetSemantics {}, style = ink(23, color))
        }
    }
}

private const val POOL_NAME = -1
private const val PICK_DISHES = -2

private val poolSaver = listSaver<Pool, String>(
    save = { listOf(it.meal.name, it.name) + it.dishes },
    restore = { Pool(Meal.valueOf(it[0]), it[1], it.drop(2)) },
)

@Composable
internal fun EditSheet(
    book: MenuBook, index: Int, catalog: List<Food>, close: () -> Unit, save: (Pool) -> Unit,
) {
    val creating = index == book.pools.size
    var pool by rememberSaveable(index, stateSaver = poolSaver) { mutableStateOf(book.draft(index)) }
    var suggested by rememberSaveable(index) { mutableStateOf(creating) }
    var editing by rememberSaveable(index) { mutableStateOf<Int?>(null) }
    val previews = rememberDishPreviews(catalog)
    val scroll = rememberScrollState()
    val back = { editing = null }
    val target = editing
    if (target == PICK_DISHES) {
        DishPicker(pool, catalog, previews, back) { pool = it; back() }
        return
    }
    if (target != null) {
        val rename = target == POOL_NAME
        val label = when {
            rename -> "奖池名称"
            target == pool.dishes.size -> "手写菜名"
            else -> "编辑菜品"
        }
        val initial = if (rename) pool.name else pool.dishes.getOrNull(target).orEmpty()
        NameSheet(label, initial, { value ->
            if (rename) book.nameTaken(index, value) else pool.dishTaken(target, value)
        }, rename, back, if (target in pool.dishes.indices) {
            { pool = pool.editDish(target, null); back() }
        } else null) { value ->
            if (rename) {
                suggested = false
                pool = pool.copy(name = value)
            } else pool = pool.editDish(target, value)
            back()
        }
        return
    }
    val duplicate = book.nameTaken(index, pool.name)
    val rename = { editing = POOL_NAME }
    Sheet(if (creating) "新建奖池" else "编辑奖池", close, {
        DishActions(catalog.isNotEmpty(), { editing = PICK_DISHES }, { editing = pool.dishes.size })
        Spacer(Modifier.height(10.dp))
        SheetActions(close, if (duplicate) "修改池名" else "保存奖池") {
            if (duplicate) rename() else save(pool)
        }
    }, scroll, "共 ${pool.dishes.size} 道") {
        Row(Modifier.fillMaxWidth().heightIn(min = 56.dp)
            .clickable(role = Role.Button, onClickLabel = "修改奖池名称", onClick = rename),
            verticalAlignment = Alignment.CenterVertically) {
            Text("池名", style = ink(16, Ochre))
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f).padding(end = 8.dp)) {
                Text(pool.name, style = ink(24))
                if (duplicate) Text("已有同名奖池，请改名", style = ink(16, Vermilion))
            }
            Mark(Symbol.Pen, Vermilion, 23.dp)
        }
        if (book.canChooseScene(index)) {
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp).selectableGroup(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Meal.entries.forEach { scene ->
                    val selected = pool.meal == scene
                    val shape = RoundedCornerShape(12.dp)
                    Row(Modifier.weight(1f).clip(shape)
                        .background(if (selected) Vermilion else Paper)
                        .border(1.dp, if (selected) Vermilion else Rule, shape)
                        .selectable(selected, role = Role.RadioButton) { pool = pool.changeScene(scene, suggested) }
                        .heightIn(min = 48.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.Center) {
                        Mark(scene.symbol, if (selected) Gold else Ochre, 24.dp)
                        Spacer(Modifier.width(5.dp))
                        Text(scene.title, style = ink(18, if (selected) Paper else Ink))
                    }
                }
            }
        }
        Divider()
        pool.dishes.forEachIndexed { i, dish ->
            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp)
                .clickable(role = Role.Button, onClickLabel = "改名或移除") { editing = i }
                .padding(vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(dish, Modifier.weight(1f), style = ink(21))
                previews[dish]?.let { Image(it, null, Modifier.size(60.dp, 48.dp)) }
                Spacer(Modifier.width(8.dp))
                Mark(Symbol.More, Ochre, 27.dp)
            }
            Divider()
        }
    }
}

@Composable
private fun NameSheet(
    title: String,
    initial: String,
    taken: (String) -> Boolean,
    rename: Boolean,
    close: () -> Unit,
    remove: (() -> Unit)?,
    accept: (String) -> Unit,
) {
    val focus = remember { FocusRequester() }
    var value by rememberSaveable { mutableStateOf(initial) }
    var error by rememberSaveable { mutableStateOf("") }
    val confirm = {
        val text = value.singleLineName().trim()
        val limit = if (rename) POOL_NAME_LIMIT else 18
        error = when {
            !text.hasVisibleName() -> "请填写名称"
            text.length > limit -> "名称最多 $limit 个字"
            taken(text) -> if (rename) "已有同名奖池" else "这道菜已经在奖池里了"
            else -> ""
        }
        if (error.isEmpty()) accept(text)
    }
    Sheet(title, close, {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            if (remove != null) Box(Modifier.width(100.dp)) { FlatAction("移除菜品", remove) }
            Box(Modifier.weight(1f)) { LacquerButton("确定", true, confirm) }
        }
    }) {
        BasicTextField(value, { value = it.singleLineName(); error = "" },
            modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp).focusRequester(focus)
                .semantics { contentDescription = title }.padding(vertical = 12.dp),
            textStyle = ink(22), singleLine = true, cursorBrush = SolidColor(Vermilion),
            keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
            keyboardActions = KeyboardActions(onDone = { confirm() }),
            decorationBox = { input ->
                Box {
                    if (value.isEmpty()) Text(if (rename) "例如：周末早茶" else "例如：肉夹馍",
                        style = ink(21, Ochre.copy(alpha = .7f)))
                    input()
                }
            })
        Divider()
        if (error.isNotEmpty()) Text(error, Modifier.padding(top = 8.dp), style = ink(16, Vermilion))
        LaunchedEffect(Unit) { focus.requestFocus() }
    }
}
