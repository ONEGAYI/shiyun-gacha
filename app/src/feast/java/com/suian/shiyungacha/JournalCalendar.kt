package com.suian.shiyungacha

import android.graphics.BitmapFactory
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.compose.animation.*
import androidx.compose.animation.core.tween
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import java.time.LocalDate
import java.time.YearMonth
import java.time.format.DateTimeFormatter

private val Pine = Color(0xFF103735)
private val Leaf = Color(0xFF174944)
private val Parchment = Color(0xFFFFF6E4)
private val VermilionInk = Color(0xFFA02F1D)
private val Marzipan = Color(0xFFF6D197)
private val Umber = Color(0xFF604D39)
private val Hairline = Color(0x2F865C32)
private val ClockLabel = DateTimeFormatter.ofPattern("HH:mm")
private val Week = "一二三四五六日"
private val PageSaver = listSaver<JournalPage, String>(
    save = { listOf(it.month.toString(), it.day?.toString().orEmpty()) },
    restore = { JournalPage.restore(it[0], it[1].ifEmpty { null }) }
)

private fun List<JournalMeal>.portions() = sumOf { meal -> meal.dishes.sumOf { it.quantity } }
private fun LocalDate.weekday() = "周" + Week[dayOfWeek.value - 1]
private fun LocalDate.label() = "${monthValue}月${dayOfMonth}日"
private fun List<JournalMeal>.summary() = joinToString("  /  ") { it.summary() }

@Composable
internal fun JournalCalendar(
    initial: JournalIndex,
    onBack: () -> Unit,
    ledger: MealLedger? = null,
    receipt: Long? = null,
) {
    val today = LocalDate.now()
    val context = LocalContext.current
    fun notify(message: String) = Toast.makeText(context, message, Toast.LENGTH_SHORT).show()
    var index by remember { mutableStateOf(initial) }
    var page by rememberSaveable(stateSaver = PageSaver) {
        mutableStateOf(receipt?.let { initial.receiptPage(it) } ?: JournalPage(YearMonth.from(today)))
    }
    var editing by remember { mutableStateOf<JournalCorrection?>(null) }
    var removed by rememberSaveable { mutableStateOf<Long?>(null) }
    val exit = { page.back(fromWall = receipt != null)?.let { page = it } ?: onBack() }
    BackHandler(enabled = editing == null) { exit() }
    val dayScroll = key(page.day) {
        val slot = page.day?.let { day -> initial.day(day).indexOfFirst { it.stamp == receipt } } ?: -1
        rememberLazyListState(initialFirstVisibleItemIndex = slot.coerceAtLeast(0))
    }
    val monthScroll = key(page.month) { rememberLazyListState() }
    val editor = editing
    if (ledger != null && editor != null) {
        CorrectionEditor(editor, ledger, { editing = it }) {
            index = JournalIndex(ledger.history())
            editing = null
        }
        return
    }
    Box(Modifier.fillMaxSize().background(Pine), contentAlignment = Alignment.TopCenter) {
        Column(Modifier.widthIn(max = 620.dp).fillMaxSize()
            .background(Brush.verticalGradient(listOf(Pine, Leaf))).statusBarsPadding()) {
            JournalBar(page.day != null && receipt == null, exit)
            AnimatedContent(page, modifier = Modifier.weight(1f).fillMaxWidth(), label = "翻食历",
                transitionSpec = {
                    val forward = targetState.day != null || targetState.month > initialState.month
                    val sign = if (forward) 1 else -1
                    (slideInHorizontally(tween(240)) { sign * it / 5 } + fadeIn(tween(190)))
                        .togetherWith(slideOutHorizontally(tween(200)) { -sign * it / 6 } + fadeOut(tween(140)))
                }) { showing ->
                val month = showing.month
                val day = showing.day
                val days = remember(index, month) { index.month(month) }
                val meals = if (day == null) emptyList() else index.day(day)
                val move = { n: Int -> if (page == showing) page = showing.move(n) }
                val open = { date: LocalDate ->
                    if (page == showing) {
                        val next = showing.select(date, index)
                        if (next == showing) notify("这天还没记录") else page = next
                    }
                }
                val touch = if (day == null) Modifier.pointerInput(month) {
                    var start = Offset.Zero
                    var last = Offset.Zero
                    detectHorizontalDragGestures(
                        onDragStart = { start = it; last = it },
                        onHorizontalDrag = { change, _ -> last = change.position },
                        onDragEnd = {
                            val d = last - start
                            val step = monthStep(d.x, d.y, size.width.toFloat())
                            if (step != 0) move(step)
                        }
                    )
                } else Modifier
                Column(Modifier.fillMaxSize().then(touch)) {
                    val count = days.values.sumOf { it.size }
                    Cover(day?.label() ?: "${month.year} 年 ${month.monthValue} 月",
                        if (day == null) "记下 ${days.size} 天   ·   $count 餐"
                        else "${day.weekday()}   ·   ${meals.size} 餐   ${meals.portions()} 份")
                    val sheet = Modifier.fillMaxSize().navigationBarsPadding()
                        .clip(RoundedCornerShape(topStart = 20.dp, topEnd = 20.dp)).background(Parchment)
                    if (day != null) {
                        LazyColumn(sheet, state = dayScroll, contentPadding = PaddingValues(horizontal = 16.dp, vertical = 12.dp)) {
                            if (meals.isEmpty()) item { BlankDay("这天还没记录") }
                            items(meals, key = { it.stamp }) { meal ->
                                val draft = remember(index, meal.stamp) { ledger?.draft(meal.stamp) }
                                MealReceipt(meal) {
                                    if (ledger != null) {
                                        RuleLine()
                                        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                                            JournalButton("撤销记录", Modifier.weight(1f), VermilionInk) {
                                                if (page == showing && editing == null) {
                                                    if (ledger.remove(meal.stamp)) {
                                                        removed = meal.stamp
                                                        index = JournalIndex(ledger.history())
                                                    } else notify("没能撤销，请重试")
                                                }
                                            }
                                            JournalButton(if (draft == null) "更正" else "继续更正",
                                                Modifier.weight(1f), Leaf, Color(0xFFE5F0E8)) {
                                                if (page == showing && index.day(day).contains(meal)) {
                                                    editing = beginCorrection(ledger, meal)
                                                    if (editing == null) notify("没能保存更正草稿，请重试")
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    } else {
                        LazyColumn(sheet, state = monthScroll, contentPadding = PaddingValues(bottom = 18.dp)) {
                            item {
                                MonthNavigation(month, today, move) {
                                    if (YearMonth.from(today) == month) open(today)
                                    else if (page == showing) page = JournalPage(YearMonth.from(today))
                                }
                                MonthGrid(showing.cells(), days, today, open)
                                RuleLine()
                            }
                            if (days.isEmpty()) item {
                                val last = index.latest
                                BlankDay(if (last == null) "点「就吃这个」，第一餐就记在这里" else "这个月还没有食记")
                                if (last != null) Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
                                    Text("最近一餐  ·  ${last.year}年${last.label()}  ›", fontSize = 16.sp,
                                        color = VermilionInk, modifier = Modifier.clickable(role = Role.Button) {
                                            if (page == showing) page = showing.recent(last)
                                        }.padding(12.dp))
                                }
                            } else {
                                items(days.keys.toList(), key = { it.toEpochDay() }) { date ->
                                    DayLine(date, days.getValue(date), today) { open(date) }
                                }
                            }
                        }
                    }
                }
            }
            removed?.let { stamp ->
                if (ledger != null) Row(Modifier.fillMaxWidth().navigationBarsPadding()
                    .padding(horizontal = 18.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text("已撤销一餐", color = Parchment, fontSize = 16.sp,
                        modifier = Modifier.weight(1f).semantics { liveRegion = LiveRegionMode.Polite })
                    JournalButton("恢复", Modifier.width(90.dp), Pine, Marzipan) {
                        if (ledger.restore(stamp)) {
                            index = JournalIndex(ledger.history())
                            removed = null
                        } else notify("没能恢复，请重试")
                    }
                }
            }
        }
    }
}

@Composable
private fun JournalBar(detail: Boolean, exit: () -> Unit) {
    val context = LocalContext.current
    val heading = remember(context) {
        context.assets.open("feast/ink/book.png").use { BitmapFactory.decodeStream(it).asImageBitmap() }
    }
    Box(Modifier.fillMaxWidth().height(54.dp).padding(horizontal = 8.dp)) {
        Row(Modifier.align(Alignment.CenterStart).clip(CircleShape)
            .clickable(role = Role.Button, onClick = exit).height(48.dp).padding(horizontal = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Chevron(false, Parchment)
            Spacer(Modifier.width(7.dp))
            Text(if (detail) "月历" else "返回", color = Parchment, fontSize = 16.sp)
        }
        Image(heading, "食记", Modifier.align(Alignment.Center).size(78.dp, 34.dp),
            colorFilter = ColorFilter.tint(Parchment))
    }
}

@Composable
private fun Cover(title: String, footer: String) {
    val art = remember { JournalVignette() }
    val short = LocalConfiguration.current.screenHeightDp < 660
    BoxWithConstraints(Modifier.fillMaxWidth().heightIn(min = if (short) 70.dp else 108.dp)) {
        val density = LocalDensity.current
        val compact = maxWidth < 350.dp || density.fontScale > 1.15f
        val width = maxWidth
        val artWidth = if (compact) width * .39f else width * .55f
        Canvas(Modifier.matchParentSize()) {
            drawIntoCanvas {
                // 大字模式优先给日期让位。端景内部仍按原纵横比绘制。
                val w = artWidth.toPx() / .55f
                it.save()
                it.translate(size.width - w, 0f)
                art.draw(it.nativeCanvas, w, size.height)
                it.restore()
            }
        }
        Column(Modifier.align(Alignment.CenterStart).padding(start = 21.dp,
            top = if (short) 3.dp else 12.dp, bottom = if (short) 6.dp else 20.dp)) {
            Text(if (compact) title.replace(" ", "") else title,
                color = Parchment, fontFamily = FontFamily.Serif,
                fontSize = with(density) { minOf(25.sp.toDp(), (width - artWidth - 27.dp) / 5.8f).toSp() },
                fontWeight = FontWeight.Bold, modifier = Modifier.semantics { heading() })
            Spacer(Modifier.height(if (short) 3.dp else 8.dp))
            Text(if (compact) footer.replace(" ", "") else footer, color = Marzipan,
                fontSize = with(density) { minOf(15.sp.toDp(), (width - artWidth - 23.dp) / 8.4f).toSp() },
                fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun Chevron(right: Boolean, tint: Color) {
    Canvas(Modifier.size(9.dp, 15.dp)) {
        val x = if (right) size.width else 0f
        val tip = Offset(x, size.height * .5f)
        drawLine(tint, Offset(size.width - x, 0f), tip, 1.7.dp.toPx(), StrokeCap.Round)
        drawLine(tint, Offset(size.width - x, size.height), tip, 1.7.dp.toPx(), StrokeCap.Round)
    }
}

@Composable
private fun MonthNavigation(month: YearMonth, today: LocalDate, move: (Int) -> Unit, home: () -> Unit) {
    val compact = LocalDensity.current.fontScale > 1.12f
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 3.dp),
        horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
        @Composable fun Turn(delta: Int) {
            val next = delta > 0
            Row(Modifier.height(48.dp).clip(CircleShape).clickable(role = Role.Button) { move(delta) }
                .semantics { contentDescription = if (next) "下个月" else "上个月" }
                .padding(horizontal = if (compact) 6.dp else 15.dp),
                horizontalArrangement = Arrangement.spacedBy(if (compact) 4.dp else 8.dp), verticalAlignment = Alignment.CenterVertically) {
                if (!next) Chevron(false, Leaf)
                Text("${month.plusMonths(delta.toLong()).monthValue}月", color = Leaf, fontSize = 16.sp,
                    maxLines = 1,
                    fontWeight = FontWeight.Medium)
                if (next) Chevron(true, Leaf)
            }
        }
        Turn(-1)
        Box(Modifier.height(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = home),
            contentAlignment = Alignment.Center) {
            Text(when {
                compact -> "今天"
                month == YearMonth.from(today) -> "今天  ·  ${today.dayOfMonth} 日"
                else -> "回到今天"
            }, maxLines = 1,
                modifier = Modifier.background(Color(0xFFF7E4CB), CircleShape)
                    .padding(horizontal = 14.dp, vertical = 5.dp),
                color = VermilionInk, fontSize = 14.sp, fontWeight = FontWeight.Bold)
        }
        Turn(1)
    }
}

@Composable
private fun MonthGrid(cells: List<LocalDate?>, days: Map<LocalDate, List<JournalMeal>>,
                      today: LocalDate, open: (LocalDate) -> Unit) {
    Column(Modifier.fillMaxWidth().padding(horizontal = 10.dp).padding(bottom = 10.dp)) {
        Row(Modifier.fillMaxWidth().padding(bottom = 6.dp)) {
            Week.forEachIndexed { i, label ->
                Box(Modifier.weight(1f), contentAlignment = Alignment.Center) {
                    Text(label.toString(), color = if (i >= 5) VermilionInk else Umber, fontSize = 14.sp)
                }
            }
        }
        cells.chunked(7).forEach { week ->
            Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min)) {
                for (date in week) {
                    val cell = Modifier.weight(1f).heightIn(min = 49.dp)
                    if (date == null) Spacer(cell)
                    else {
                        val items = days[date].orEmpty()
                        val now = date == today
                        val label = when {
                            items.isNotEmpty() -> "${items.size}餐"
                            now -> "今天"
                            else -> ""
                        }
                        val shape = RoundedCornerShape(11.dp)
                        val stamp = when {
                            items.isNotEmpty() -> Modifier.background(if (now) VermilionInk else Color(0xFFF7DEC3), shape)
                            now -> Modifier.border(1.5.dp, VermilionInk, shape)
                            else -> Modifier
                        }
                        val text = if (items.isEmpty()) "无记录" else "$label，" + items.summary()
                        val ink = when {
                            now && items.isNotEmpty() -> Color.White
                            now || items.isNotEmpty() -> VermilionInk
                            date > today -> Color(0xFF796E5F)
                            else -> Pine
                        }
                        Column(cell.fillMaxHeight().padding(2.dp).clip(shape).then(stamp)
                            .clickable(role = Role.Button) { open(date) }
                            .semantics(mergeDescendants = true) {
                                contentDescription = "${date.label()} ${date.weekday()}，$text"
                            }.padding(vertical = 3.dp),
                            verticalArrangement = Arrangement.Center,
                            horizontalAlignment = Alignment.CenterHorizontally) {
                            Text("${date.dayOfMonth}", color = ink, fontSize = 17.sp, lineHeight = 20.sp,
                                fontWeight = if (now || items.isNotEmpty()) FontWeight.Bold else FontWeight.Normal)
                            if (label.isNotEmpty()) Text(label, color = ink, fontSize = 12.sp,
                                maxLines = 1, lineHeight = 15.sp, fontWeight = FontWeight.Medium)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun RuleLine() {
    Spacer(Modifier.fillMaxWidth().padding(horizontal = 20.dp).height(1.dp).background(Hairline))
}

@Composable
private fun DayLine(date: LocalDate, meals: List<JournalMeal>, today: LocalDate, open: () -> Unit) {
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = open)
        .padding(horizontal = 20.dp, vertical = if (LocalConfiguration.current.screenHeightDp < 660) 7.dp else 14.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Column(Modifier.width(43.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text("${date.dayOfMonth}", color = VermilionInk, fontWeight = FontWeight.Bold,
                fontFamily = FontFamily.Serif, fontSize = 25.sp)
            Text(if (date == today) "今天" else date.weekday(), fontSize = 13.sp, color = Umber)
        }
        Spacer(Modifier.padding(horizontal = 12.dp).width(1.dp).height(42.dp).background(Hairline))
        Column(Modifier.weight(1f)) {
            Text("${meals.size} 餐  ·  ${meals.portions()} 份", fontSize = 14.sp, color = Umber)
            Spacer(Modifier.height(4.dp))
            Text(meals.summary(), fontSize = 17.sp, color = Pine, maxLines = 2,
                lineHeight = 23.sp, fontWeight = FontWeight.Medium, overflow = TextOverflow.Ellipsis)
        }
        Spacer(Modifier.width(12.dp))
        Chevron(true, Umber)
    }
    RuleLine()
}

@Composable
private fun BlankDay(text: String) {
    Text(text, modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 24.dp),
        color = Umber, textAlign = androidx.compose.ui.text.style.TextAlign.Center, fontSize = 16.sp)
}

@Composable
private fun MealReceipt(meal: JournalMeal, actions: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(vertical = 8.dp)
        .background(Color(0xFFFFFDFA), RoundedCornerShape(16.dp))
        .border(1.dp, Hairline, RoundedCornerShape(16.dp)).padding(horizontal = 16.dp, vertical = 15.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(meal.time.format(ClockLabel), color = Parchment, fontWeight = FontWeight.Bold, fontSize = 15.sp,
                modifier = Modifier.background(VermilionInk, RoundedCornerShape(7.dp))
                    .padding(horizontal = 9.dp, vertical = 5.dp))
            Text(meal.pool ?: "这一餐", color = Pine, fontFamily = FontFamily.Serif,
                fontSize = 20.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f).padding(horizontal = 12.dp))
            Text("${meal.dishes.sumOf { it.quantity }} 份", color = Umber, fontSize = 14.sp)
        }
        Canvas(Modifier.fillMaxWidth().height(24.dp)) {
            drawLine(Hairline, Offset(0f, center.y), Offset(size.width, center.y), 1.dp.toPx(),
                pathEffect = PathEffect.dashPathEffect(floatArrayOf(4.dp.toPx(), 4.dp.toPx())))
        }
        meal.dishes.forEachIndexed { i, item ->
            Row(Modifier.fillMaxWidth().padding(vertical = 5.dp), verticalAlignment = Alignment.CenterVertically) {
                item.category?.let {
                    Text(it, color = Umber, fontSize = 14.sp,
                        modifier = Modifier.widthIn(max = 85.dp).background(Parchment, RoundedCornerShape(5.dp))
                            .padding(horizontal = 6.dp, vertical = 3.dp))
                    Spacer(Modifier.width(10.dp))
                }
                Column(Modifier.weight(1f)) {
                    Text(item.name, fontSize = 18.sp, lineHeight = 25.sp, color = Pine, fontWeight = FontWeight.Medium)
                    meal.detail(i)?.let { Text(it, color = Umber, fontSize = 14.sp, lineHeight = 20.sp) }
                }
                if (item.quantity > 1) Text("  ×${item.quantity}", color = VermilionInk,
                    fontWeight = FontWeight.Bold, fontSize = 16.sp)
            }
        }
        if (meal.showAmounts) {
            Row(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Text("预计合计  ${meal.estimatedFen?.let(::formatFen) ?: "未知"}", fontSize = 15.sp, color = Umber,
                    modifier = Modifier.weight(1f))
                Text("实付  ${meal.actualFen?.let(::formatFen) ?: "未填"}", fontSize = 17.sp, color = VermilionInk,
                    fontWeight = FontWeight.Bold, textAlign = androidx.compose.ui.text.style.TextAlign.End,
                    modifier = Modifier.weight(1f))
            }
        }
        Spacer(Modifier.height(8.dp))
        actions()
    }
}

@Composable
private fun JournalButton(
    label: String, modifier: Modifier, ink: Color, paper: Color = Color.Transparent,
    enabled: Boolean = true, onClick: () -> Unit,
) {
    Box(modifier.heightIn(min = 48.dp).clip(CircleShape)
        .background(if (enabled) paper else Umber.copy(alpha = .15f))
        .clickable(role = Role.Button, enabled = enabled, onClick = onClick)
        .padding(horizontal = 6.dp, vertical = 8.dp), contentAlignment = Alignment.Center) {
        Text(label, color = if (enabled) ink else Umber, fontWeight = FontWeight.Medium, fontSize = 16.sp)
    }
}

@Composable
private fun CorrectionEditor(
    edit: JournalCorrection, ledger: MealLedger, change: (JournalCorrection) -> Unit, close: () -> Unit,
) {
    val stamp = edit.meal.stamp
    val keyboard = LocalSoftwareKeyboardController.current
    var error by remember { mutableStateOf<String?>(null) }
    fun finish(ok: Boolean) {
        if (ok) {
            keyboard?.hide()
            close()
        } else error = "没能保存，请重试"
    }
    fun update(next: JournalCorrection) {
        change(next)
        error = if (next.saveDraft(ledger)) null else "草稿未保存，返回时将重试"
    }
    val keyboardUp = WindowInsets.ime.getBottom(LocalDensity.current) > 0
    val leave = {
        if (keyboardUp && keyboard != null) keyboard.hide()
        else finish(edit.saveDraft(ledger))
    }
    BackHandler { leave() }
    Column(Modifier.fillMaxSize().background(Pine).safeDrawingPadding().imePadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 5.dp),
            verticalAlignment = Alignment.CenterVertically) {
            JournalButton("返回", Modifier.width(68.dp), Parchment, onClick = leave)
            Text("更正食记", fontSize = 19.sp, fontWeight = FontWeight.Bold, color = Parchment,
                textAlign = androidx.compose.ui.text.style.TextAlign.Center,
                modifier = Modifier.weight(1f).semantics { heading() })
            Spacer(Modifier.width(68.dp))
        }
        Column(Modifier.weight(1f).fillMaxWidth().background(Parchment, RoundedCornerShape(topStart = 18.dp, topEnd = 18.dp))
            .verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 14.dp)) {
            val time = edit.meal.time
            Text("${time.toLocalDate().label()}   ${time.format(ClockLabel)}   ·   ${edit.meal.pool.orEmpty()}",
                fontSize = 16.sp, color = Umber)
            Text("定餐时预计合计  ${edit.meal.estimatedFen?.let(::formatFen) ?: "未知"}", fontSize = 15.sp,
                color = Umber, modifier = Modifier.padding(top = 10.dp))
            ReceiptField("实付（元，可留空）", edit.actualInput, edit.invalidAmount, KeyboardType.Decimal) {
                update(edit.copy(actualInput = it))
            }
            if (edit.invalidAmount) Text("请输入有效的非负金额，最多两位小数", color = VermilionInk,
                fontSize = 14.sp, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite })
            edit.rows.forEachIndexed { i, dish ->
                fun revise(row: JournalDish) = update(edit.replace(i, row))
                Column(Modifier.fillMaxWidth().padding(top = 12.dp).background(Color.White, RoundedCornerShape(16.dp))
                    .border(1.dp, Hairline, RoundedCornerShape(16.dp)).padding(12.dp)) {
                    Text("当前 · ${edit.meal.dishes[i].name}", color = VermilionInk, fontSize = 15.sp)
                    edit.meal.detail(i)?.let { Text(it, color = Umber, fontSize = 14.sp, lineHeight = 20.sp) }
                    ReceiptField("菜名", dish.name) { revise(dish.copy(name = it)) }
                    ReceiptField("分类", dish.category.orEmpty()) { revise(dish.copy(category = it)) }
                    Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("份数", color = Umber, fontSize = 16.sp, modifier = Modifier.weight(1f))
                        JournalButton("−", Modifier.width(48.dp).semantics { contentDescription = "减少份数" },
                            Leaf, Parchment, dish.quantity > 1) { revise(dish.copy(quantity = dish.quantity - 1)) }
                        Text(dish.quantity.toString(), fontSize = 18.sp, color = Pine,
                            modifier = Modifier.padding(horizontal = 14.dp))
                        JournalButton("＋", Modifier.width(48.dp).semantics { contentDescription = "增加份数" },
                            Leaf, Parchment, dish.quantity < edit.maxQuantity(i)) {
                            revise(dish.copy(quantity = dish.quantity + 1))
                        }
                    }
                }
            }
        }
        Column(Modifier.fillMaxWidth().background(Parchment).padding(horizontal = 15.dp, vertical = 9.dp)) {
            error?.let { Text(it, color = VermilionInk, modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }) }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                JournalButton("取消更正", Modifier.weight(1f), Leaf) { finish(ledger.cancelDraft(stamp)) }
                JournalButton("保存更正", Modifier.weight(1.3f), Parchment, VermilionInk, edit.valid) {
                    finish(edit.save(ledger))
                }
            }
        }
    }
}

@Composable
private fun ReceiptField(
    label: String, value: String, isError: Boolean = !value.hasVisibleName(),
    keyboardType: KeyboardType = KeyboardType.Text, change: (String) -> Unit,
) {
    OutlinedTextField(value, onValueChange = change, singleLine = true,
        modifier = Modifier.fillMaxWidth().padding(top = 5.dp), label = { Text(label) },
        keyboardOptions = KeyboardOptions(keyboardType = keyboardType),
        isError = isError, shape = RoundedCornerShape(10.dp),
        colors = OutlinedTextFieldDefaults.colors(focusedBorderColor = Leaf, focusedLabelColor = Pine,
            unfocusedBorderColor = Umber.copy(alpha = .45f), cursorColor = VermilionInk))
}
