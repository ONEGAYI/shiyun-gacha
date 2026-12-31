package com.suian.shiyungacha

import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animate
import androidx.compose.animation.core.tween
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.gestures.Orientation
import androidx.compose.foundation.gestures.draggable
import androidx.compose.foundation.gestures.rememberDraggableState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.listSaver
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

private val roundSaver = listSaver<Round, Any>(
    save = { state ->
        state.draw?.let { listOf(it.id, it.meal.name, it.dish, it.quality.name, state.playing) }
            ?: emptyList()
    },
    restore = {
        Round(Draw(it[0] as Long, Meal.valueOf(it[1] as String), it[2] as String,
            Quality.valueOf(it[3] as String)), it[4] as Boolean)
    }
)

data class MarketFrame(val pools: List<Meal>, val position: Float, val quality: Quality)

/** 首页和被系统直接恢复的食记都先打开存档。读取失败时不创建空档覆盖原文件。 */
@Composable
internal fun <T : Any> readFamilyData(owner: Any, label: String, read: () -> T): T? {
    var reload by remember(owner) { mutableIntStateOf(0) }
    val data = remember(owner, reload) {
        try { read() } catch (_: Exception) { null }
    }
    if (data == null) {
        Column(Modifier.fillMaxSize().background(Night).safeDrawingPadding().padding(24.dp),
            verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
            Text("暂时无法读取" + label, style = goldText(21), textAlign = TextAlign.Center)
            Text("已保留原来的数据", Modifier.padding(vertical = 18.dp), style = goldText(17))
            LacquerButton("重新读取", true) { reload++ }
        }
    }
    return data
}

@Composable
fun ShiyunHome(
    stage: @Composable (MarketFrame, Draw?, Boolean, (Long) -> Unit) -> Unit,
    onReport: () -> Unit,
) {
    val context = LocalContext.current
    val room = context.applicationContext as? DiningRoom
    val store = remember(context) { HomeStore(context, room) }
    val initial = readFamilyData(store, "菜单、待选餐或食记", store::open) ?: return
    var round by rememberSaveable(stateSaver = roundSaver) { mutableStateOf(Round()) }
    var latestId by rememberSaveable { mutableLongStateOf(0L) }
    fun draw(menu: MealMenu, quality: Quality, from: Long? = null) {
        val pool = Pool(menu.meal, menu.name, menu.dishes.map { it.name })
        latestId = maxOf(System.currentTimeMillis(), latestId + 1)
        round = round.start(MenuBook(listOf(pool), quality = quality), from, latestId)
    }
    val home = remember(store, initial) {
        HomeControl(context, store, room, initial) { menu, quality -> draw(menu, quality) }
    }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { home.returned() }
    val scroll = remember(home) { mutableStateOf(MarketScroll(home.book.meal.ordinal)) }
    val move: (MarketScroll) -> Unit = remember(home) {
        { next ->
            scroll.value = next
            val page = next.position.roundToInt()
            if (next.ready(page) && page != home.book.meal.ordinal) home.scene(Meal.entries[page])
        }
    }
    val glide = scroll.value.glide
    LaunchedEffect(glide) {
        if (glide == null) return@LaunchedEffect
        animate(0f, 1f, animationSpec = tween(glide.millis, easing = LinearEasing)) { t, _ ->
            if (scroll.value.glide === glide) move(scroll.value.at(t))
        }
    }

    val current = round.draw
    val market = MarketFrame(home.book.scenes, scroll.value.position, home.book.quality)
    val onFinish: (Long) -> Unit = remember { { id -> round = round.finish(id) } }
    Box(Modifier.fillMaxSize().background(Night)) {
        stage(market, current, round.playing, onFinish)
        if (current == null) {
            FamilyMarket(home, scroll, move, onReport)
        } else if (!round.playing) {
            val done = { round = round.dismiss(current.id) }
            BackHandler(onBack = done)
            key(current.id) {
                Result(current, done, { home.book.active?.let { draw(it, home.book.quality, current.id) } })
            }
        }
    }
}

@Composable
private fun FamilyMarket(
    home: HomeControl,
    scroll: State<MarketScroll>,
    move: (MarketScroll) -> Unit,
    report: () -> Unit,
) {
    val route = home.path
    val book = route.lobby
    val current = book.meal.ordinal
    val last = Meal.entries.lastIndex
    val settled by remember(scroll, current) { derivedStateOf { scroll.value.ready(current) } }
    val gliding by remember(scroll) { derivedStateOf { scroll.value.glide != null } }
    val free = !home.busy && route.panel == null && route.basket == null && home.sheet == null
    fun step(next: Int): Boolean {
        if (!free || !scroll.value.ready(current) || next !in 0..last) return false
        move(scroll.value.select(next))
        return true
    }
    BackHandler(!settled && free) { move(scroll.value.select(current)) }
    var width by remember { mutableIntStateOf(1) }
    val drag = rememberDraggableState { dx -> move(scroll.value.drag(-dx / width, last)) }
    // 文档选择器返回时编辑页可能已被系统重建，回调始终使用最新菜单。
    val packs = home.room?.packs?.let { store ->
        rememberPackTransfer(home, store) { menu ->
            home.settings(home.book.choose(menu.id))
            move(MarketScroll(menu.meal.ordinal))
            home.measure()
        }
    }
    val transfer = rememberMenuTransfer(packs, { home.path.previewImport(it) }) { menu ->
        home.importMenu(menu).also { saved ->
            if (saved) move(MarketScroll(menu.meal.ordinal))
        }
    }
    val edit = route.basket
    if (edit == null) {
        Box(Modifier.fillMaxSize()
            .onSizeChanged { width = it.width.coerceAtLeast(1) }
            .draggable(
                state = drag,
                orientation = Orientation.Horizontal,
                enabled = free,
                startDragImmediately = gliding,
                onDragStarted = { move(scroll.value.grab()) },
                onDragStopped = { velocity -> move(scroll.value.release(-velocity / width, last)) },
            )
            .semantics {
                horizontalScrollAxisRange = ScrollAxisRange(
                    value = { scroll.value.position.coerceIn(0f, last.toFloat()) },
                    maxValue = { last.toFloat() },
                )
                scrollBy { x, _ -> x != 0f && step(current + if (x > 0f) 1 else -1) }
                if (current > 0) pageLeft { step(current - 1) }
                if (current < last) pageRight { step(current + 1) }
            }) {
            Scrim()
            MarketFront(home, scroll, settled && free) { step(it) }
        }
    } else {
        BackHandler { home.back() }
        val actions = remember(home) {
            PickerActions(home::change, { home.back() }, { home.back(true) }, { home.edit(it) },
                { home.edit(create = true) }, home::deleteMenu, home::measure, home::save)
        }
        CompositionLocalProvider(LocalPackLibrary provides (packs?.library ?: LocalPackLibrary.current)) {
            PantryEditor(edit, book.here, book.active?.id,
                book.menus.any { it.id == edit.menu.id }, route.supplying, actions, transfer, home,
                openMarket = if (packs?.canOpenMarket == true) { { packs.showMarket() } } else null)
        }
    }

    if (route.panel != null && !route.supplying) PortionSheet(home, route.panel)
    when (home.sheet) {
        ExtraSheet.Settings -> SettingsSheet(home, packs) { home.show(null); report() }
        ExtraSheet.Archive -> ArchiveSheet(home)
        ExtraSheet.Prices -> if (edit != null) BatchPriceSheet(edit, home::change) { home.show(null) }
        null -> Unit
    }
    home.notice?.let { note ->
        LaunchedEffect(note) {
            kotlinx.coroutines.delay(if (note.undo != null) 8000L else 4500L)
            if (home.notice === note) home.notice = null
        }
        if (route.panel == null && home.sheet == null) NoticeBar(note)
    }
    home.entrance.waiting?.let { action ->
        LaunchedEffect(action) { home.entrance.continueWhenReady(action) }
        PackProgress("打开菜品库", "返回") { home.entrance.cancel(action) }
    }
}

@Composable
private fun Scrim() {
    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(
        0f to Color(0x6006141F), .1f to Color.Transparent, .64f to Color.Transparent,
        .85f to Color(0x8005141A), 1f to Color(0xEF07171B))))
}

internal fun goldText(size: Int) = TextStyle(
    color = Gold, fontFamily = FontFamily.Serif, fontWeight = FontWeight.Bold,
    fontSize = size.sp, shadow = Shadow(Color(0xAA150A00), Offset(0f, 3f), 5f)
)

@Composable
private fun Result(draw: Draw, done: () -> Unit, again: () -> Unit) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val compact = maxHeight < 680.dp
        if (draw.meal != Meal.BREAKFAST) {
            val width = minOf(maxWidth, 440.dp).value
            Image(painterResource(R.drawable.fortune), null, Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
            Scrim()

            // A soft steam halo keeps the red name legible over the scroll.
            Canvas(Modifier.align(Alignment.TopCenter).statusBarsPadding()
                .padding(top = maxHeight * .07f).fillMaxWidth().height((width * .39f).dp)) {
                scale(1f, .28f, center) {
                    drawCircle(Brush.radialGradient(
                        0f to Color(0xDDFFF0D9), .62f to Color(0xADFFE5C6), 1f to Color.Transparent,
                        center = center, radius = size.width * .66f
                    ), size.width * .66f)
                }
            }
            Column(Modifier.align(Alignment.TopCenter).statusBarsPadding()
                .padding(top = maxHeight * .07f).fillMaxWidth(),
                horizontalAlignment = Alignment.CenterHorizontally) {
                Stars(width)
                val length = draw.dish.length
                val size = when {
                    length <= 5 -> .165f
                    length <= 10 -> .86f / length
                    else -> .072f
                } * width
                Text(draw.dish,
                    Modifier.fillMaxWidth(.94f).semantics { liveRegion = LiveRegionMode.Polite },
                    style = TextStyle(
                        color = Color(0xFF7E100A), textAlign = TextAlign.Center, fontSize = size.sp,
                        lineHeight = (size * 1.18f).sp, fontFamily = FontFamily.Serif,
                        fontWeight = FontWeight.Bold, shadow = Shadow(Color(0xFFFFEACC), Offset.Zero, 12f)),
                    maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
        } else {
            Box(Modifier.align(Alignment.BottomCenter).fillMaxHeight(.23f)
                .navigationBarsPadding().widthIn(max = 480.dp).fillMaxWidth()
                .padding(horizontal = 16.dp), contentAlignment = Alignment.Center) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    BreakfastAction("就吃这个", Modifier.weight(1f), done)
                    BreakfastAction("再抽一次", Modifier.weight(1f), again, replay = true)
                }
            }
            return@BoxWithConstraints
        }
        Column(Modifier.align(Alignment.BottomCenter).navigationBarsPadding()
            .widthIn(max = 480.dp).fillMaxWidth().padding(horizontal = 18.dp)
            .padding(bottom = if (compact) 6.dp else 14.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            LacquerButton("就吃这个", compact, done)
            Spacer(Modifier.height(6.dp))
            Row(Modifier.clip(RoundedCornerShape(22.dp)).background(Color(0x8509181A))
                .clickable(role = Role.Button, onClick = again)
                .heightIn(min = 52.dp).padding(horizontal = 22.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Mark(Symbol.Again, Gold, 26.dp)
                Spacer(Modifier.width(12.dp))
                Text("再抽一次", style = goldText(23))
            }
        }
    }
}

@Composable
private fun BreakfastAction(label: String, modifier: Modifier, click: () -> Unit, replay: Boolean = false) {
    val shape = RoundedCornerShape(17.dp)
    val lacquer = if (replay) listOf(Color(0xF1233938), Color(0xF10A1B1F))
        else listOf(Color(0xFFC93F25), Color(0xFFAA230F), Color(0xFF781107))
    val trim = Brush.verticalGradient(listOf(Color(0xFFFFE9A2), Color(0xFFCA8434)))
    BoxWithConstraints(modifier.height(60.dp).clip(shape)
        .background(Brush.verticalGradient(lacquer))
        .border(if (replay) 1.dp else 1.5.dp, trim, shape)
        .clickable(role = Role.Button, onClick = click), contentAlignment = Alignment.Center) {
        val available = maxWidth - if (replay) 42.dp else 18.dp
        val font = with(androidx.compose.ui.platform.LocalDensity.current) {
            minOf(23.sp.toPx(), available.coerceAtLeast(1.dp).toPx() / 4.2f, maxHeight.toPx() * .47f).toSp()
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (replay) {
                Mark(Symbol.Again, Gold, 21.dp)
                Spacer(Modifier.width(6.dp))
            }
            Text(label, maxLines = 1, style = goldText(23).copy(fontSize = font,
                color = if (replay) Gold else Color(0xFFFFF1CB)))
        }
    }
}

@Composable
private fun Stars(width: Float) {
    val time = remember { Animatable(0f) }
    LaunchedEffect(Unit) { time.animateTo(5.8f, tween(520)) }
    Canvas(Modifier.size((width * .52f).dp, (width * .13f).dp)
        .semantics { contentDescription = "五星" }) {
        val step = size.width / 5
        repeat(5) { n ->
            val t = (time.value - n).coerceIn(0f, 1f)
            val radius = step * .40f * t
            val path = Path().apply {
                repeat(10) { i ->
                    val a = (i - 5) * PI / 5 + PI / 2
                    val r = if (i % 2 == 0) radius else radius * .46f
                    val x = r * cos(a).toFloat()
                    val y = r * sin(a).toFloat()
                    if (i == 0) moveTo(x, y) else lineTo(x, y)
                }
                close()
            }
            translate((n + .5f) * step, step * (.38f + (n - 2) * (n - 2) * .08f)) {
                translate(0f, 2.dp.toPx()) { drawPath(path, Color(0x855F2A03)) }
                drawPath(path, Brush.verticalGradient(listOf(Color(0xFFFFEA84), Color(0xFFFFA408)),
                    -step * .4f, step * .4f))
            }
        }
    }
}
