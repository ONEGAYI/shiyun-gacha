package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties

private val Paper = Color(0xFFFFF0DB)
private val Rule = Color(0x548C6335)
private fun ink(size: Int, tone: Color = Ink) = TextStyle(color = tone, fontSize = size.sp,
    fontWeight = FontWeight.Bold, fontFamily = FontFamily.Serif)

@Composable
internal fun Sheet(
    title: String,
    close: () -> Unit,
    footer: @Composable () -> Unit,
    scroll: ScrollState = rememberScrollState(),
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
private fun Option(label: String, selected: Boolean, action: () -> Unit, scene: Meal? = null, auto: Boolean = false) {
    Row(Modifier.fillMaxWidth().heightIn(min = 62.dp)
        .selectable(selected = selected, role = Role.RadioButton, onClick = action)
        .padding(horizontal = 9.dp, vertical = 5.dp),
        verticalAlignment = Alignment.CenterVertically) {
        if (scene != null) {
            Mark(when (scene) {
                Meal.BREAKFAST -> Symbol.Sunrise
                Meal.LUNCH -> Symbol.Sun
                Meal.DINNER -> Symbol.Moon
            }, Ochre, 35.dp)
            Spacer(Modifier.width(14.dp))
        }
        Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
            Text(label, Modifier.weight(1f, fill = false), style = ink(23),
                overflow = TextOverflow.Ellipsis, maxLines = 2)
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
    add: () -> Unit, addExample: (() -> Unit)?,
) {
    Sheet("选择奖池", close, {
        if (addExample != null) {
            FlatAction("＋ 添加早餐示例", addExample)
            Divider()
        }
        FlatAction("＋ 新建奖池", add)
    }) {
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

@Composable
internal fun EditSheet(book: MenuBook, index: Int, close: () -> Unit, save: (Pool) -> Unit) {
    val original = book.pools.getOrNull(index)
    var name by rememberSaveable { mutableStateOf(original?.name.orEmpty()) }
    var meal by rememberSaveable { mutableStateOf(original?.meal ?: book.active.meal) }
    var dishes by rememberSaveable { mutableStateOf(ArrayList(original?.dishes.orEmpty())) }
    val scroll = rememberScrollState()
    var editing by rememberSaveable {
        mutableStateOf<Int?>(if (original == null) POOL_NAME else null)
    }
    val target = editing
    if (target != null) {
        val rename = target == POOL_NAME
        val label = when {
            rename -> "奖池名称"
            target == dishes.size -> "添加菜品"
            else -> "编辑菜品"
        }
        val initial = if (rename) name else dishes.getOrNull(target).orEmpty()
        val others = if (rename) book.pools.filterIndexed { i, _ -> i != index }.map { it.name }
            else dishes.filterIndexed { i, _ -> i != target }
        NameSheet(label, initial, others, rename, {
            if (name.isEmpty()) close() else editing = null
        }, if (!rename && target in dishes.indices) {
            { dishes = ArrayList(dishes).apply { removeAt(target) }; editing = null }
        } else null) { value ->
            when {
                rename -> name = value
                target == dishes.size -> dishes = ArrayList(dishes).apply { add(value) }
                else -> dishes = ArrayList(dishes).apply { set(target, value) }
            }
            editing = null
        }
        return
    }
    Sheet(if (original == null) "新建奖池" else "编辑奖池", close, {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.weight(1f)) { FlatAction("＋ 添加菜品") { editing = dishes.size } }
            Box(Modifier.weight(1f)) { LacquerButton("保存", true) { save(Pool(meal, name, dishes)) } }
        }
    }, scroll) {
        Row(Modifier.fillMaxWidth().heightIn(min = 62.dp)
            .clickable(role = Role.Button, onClickLabel = "修改奖池名称") { editing = POOL_NAME },
            verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).padding(end = 12.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(name, Modifier.weight(1f, fill = false), style = ink(26))
                Spacer(Modifier.width(10.dp))
                Mark(Symbol.Pen, Ochre, 24.dp)
            }
            Text("${dishes.size} 道菜", style = ink(16, Ochre))
        }
        if (book.canChooseScene(index)) {
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Meal.entries.forEach { scene ->
                    val selected = meal == scene
                    Box(Modifier.weight(1f).clip(RoundedCornerShape(12.dp))
                        .background(if (selected) Vermilion else Rule)
                        .selectable(selected, role = Role.RadioButton) { meal = scene }.height(48.dp),
                        contentAlignment = Alignment.Center) {
                        Text(scene.title, style = ink(18, if (selected) Paper else Ink))
                    }
                }
            }
        }
        Divider()
        dishes.forEachIndexed { i, dish ->
            Row(Modifier.fillMaxWidth().heightIn(min = 56.dp)
                .clickable(role = Role.Button, onClickLabel = "编辑菜品") { editing = i }
                .padding(horizontal = 6.dp, vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(dish, Modifier.weight(1f), style = ink(21))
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
    others: List<String>,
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
            text in others -> if (rename) "已有同名奖池" else "这道菜已经在奖池里了"
            else -> ""
        }
        if (error.isEmpty()) accept(text)
    }
    Sheet(title, close, {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            if (remove != null) Box(Modifier.weight(1f)) { FlatAction("删除菜品", remove) }
            Box(Modifier.weight(1f)) { LacquerButton("确定", true, confirm) }
        }
    }) {
        BasicTextField(value, { value = it.singleLineName(); error = "" },
            modifier = Modifier.fillMaxWidth().focusRequester(focus)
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
