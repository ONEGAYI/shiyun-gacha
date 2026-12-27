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

@Composable
fun ShiyunHome(
    stage: @Composable (MarketFrame, Draw?, Boolean, (Long) -> Unit) -> Unit,
    onReport: () -> Unit,
) {
    val context = LocalContext.current
    val dining = context.applicationContext as? FamilyDining
    val prefs = remember(context) { context.getSharedPreferences("kitchen", Context.MODE_PRIVATE) }
    var lobby by remember(prefs, dining) {
        val reviewKey = "family.unreviewed"
        val oldPages = prefs.getStringSet(reviewKey, null)?.map { it.toInt() }?.toSet()
        mutableStateOf(FamilyLobby.open(prefs.getString("menu.v1", null), dining, oldPages) { raw, pages ->
            prefs.edit().putString("menu.v1", raw)
                .putStringSet(reviewKey, pages.map { it.toString() }.toSet()).apply()
        })
    }
    var entering by remember { mutableStateOf(false) }
    if (dining != null) {
        LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
            lobby = lobby.refresh()
            entering = false
        }
    }
    val book = lobby.book
    var round by rememberSaveable(stateSaver = roundSaver) { mutableStateOf(Round()) }
    var latestId by rememberSaveable { mutableLongStateOf(0L) }
    val scroll = remember { mutableStateOf(MarketScroll(book.page)) }

    val move: (MarketScroll) -> Unit = remember(scroll) {
        { next ->
            scroll.value = next
            val page = next.position.roundToInt()
            if (next.ready(page) && page != lobby.book.page) {
                lobby = lobby.save(lobby.book.copy(page = page))
            }
        }
    }

    val glide = scroll.value.glide
    LaunchedEffect(glide) {
        if (glide == null) return@LaunchedEffect
        animate(0f, 1f, animationSpec = tween(glide.millis, easing = LinearEasing)) { t, _ ->
            // 手指接管与旧协程取消可能相差一帧，不让旧动量污染新手势。
            if (scroll.value.glide === glide) move(scroll.value.at(t))
        }
    }

    fun draw(from: Long?) {
        if (!scroll.value.ready(book.page)) return
        latestId = maxOf(System.currentTimeMillis(), latestId + 1)
        round = round.start(book, from, latestId)
    }

    fun enter(journal: Boolean) {
        if (entering || !scroll.value.ready(book.page)) return
        if (!journal && lobby.action !in listOf(FamilyLobby.Action.Draw, FamilyLobby.Action.Continue)) return
        if (dining == null) {
            draw(null)
        } else {
            entering = true
            dining.enter(context, book, journal)
        }
    }

    val current = round.draw
    val meals = remember(book.pages) { book.pages.map { it.meal } }
    val market = MarketFrame(meals, scroll.value.position, book.quality)
    val onFinish: (Long) -> Unit = remember { { id -> round = round.finish(id) } }
    Box(Modifier.fillMaxSize().background(Night)) {
        stage(market, round.draw, round.playing, onFinish)
        if (current == null) {
            Lobby(lobby, scroll, move, { lobby = it }, ::enter, onReport)
        } else if (!round.playing) {
            val done = { round = round.dismiss(current.id) }
            BackHandler(onBack = done)
            key(current.id) {
                Result(current, done, { draw(current.id) })
            }
        }
    }
}

private enum class Panel { Choose, Edit, Add, Settings, Plan, Pending }

@Composable
private fun Lobby(
    lobby: FamilyLobby,
    scroll: State<MarketScroll>,
    move: (MarketScroll) -> Unit,
    publish: (FamilyLobby) -> Unit,
    enter: (journal: Boolean) -> Unit,
    report: () -> Unit,
) {
    var panel by rememberSaveable { mutableStateOf<Panel?>(null) }
    val dismiss = { panel = null }
    val book = lobby.book
    val plan = lobby.plan
    val current = book.page
    val pool = book.active
    val last = book.pages.lastIndex
    val settled by remember(scroll, current) { derivedStateOf { scroll.value.ready(current) } }
    val gliding by remember(scroll) { derivedStateOf { scroll.value.glide != null } }
    fun ready() = panel == null && scroll.value.ready(current)
    fun edit(target: Panel) {
        if (!ready()) return
        panel = when {
            plan?.pending == true -> Panel.Pending
            book.preview -> Panel.Add
            lobby.action == FamilyLobby.Action.Review || pool.dishes.isEmpty() -> Panel.Edit
            else -> target
        }
    }
    fun saveAndSelect(next: MenuBook) {
        publish(lobby.save(next, fromEditor = true))
        // 从预览建池时页号可能前移。场景没换就留在原机位，不穿过无关摊位。
        move(if (next.active.meal == pool.meal) MarketScroll(next.page) else scroll.value.select(next.page))
        dismiss()
    }
    fun step(direction: Int): Boolean {
        val next = current + direction
        if (!ready() || next !in 0..last) return false
        move(scroll.value.select(next))
        return true
    }
    BackHandler(!settled && panel == null) { move(scroll.value.select(current)) }

    var width by remember { mutableIntStateOf(1) }
    val drag = rememberDraggableState { dx ->
        move(scroll.value.drag(-dx / width, last))
    }
    Box(Modifier.fillMaxSize()
        .onSizeChanged { width = it.width.coerceAtLeast(1) }
        .draggable(
            state = drag,
            orientation = Orientation.Horizontal,
            enabled = panel == null,
            startDragImmediately = gliding,
            onDragStarted = { move(scroll.value.grab()) },
            onDragStopped = { velocity -> move(scroll.value.release(-velocity / width, last)) },
        )
        .semantics {
            horizontalScrollAxisRange = ScrollAxisRange(
                value = { scroll.value.position.coerceIn(0f, last.toFloat()) },
                maxValue = { last.toFloat() },
            )
            scrollBy { x, _ -> x != 0f && step(if (x > 0f) 1 else -1) }
            if (current > 0) pageLeft { step(-1) }
            if (current < last) pageRight { step(1) }
        }) {
        Scrim()
        BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding()) {
            val wide = maxWidth > maxHeight && maxWidth >= 540.dp
            val compact = maxHeight < 620.dp
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 5.dp),
                verticalAlignment = Alignment.CenterVertically) {
                if (plan != null) {
                    MarketTool(Symbol.Pen, "编辑奖池", settled) { edit(Panel.Edit) }
                }
                Spacer(Modifier.weight(1f))
                if (lobby.family) {
                    MarketTool(Symbol.Journal, "食记", settled) { if (ready()) enter(true) }
                    Spacer(Modifier.width(8.dp))
                }
                MarketTool(Symbol.Gear, "画质设置", settled) { if (ready()) panel = Panel.Settings }
            }
            val title = if (wide) {
                Modifier.padding(top = 8.dp).width(minOf(420.dp, maxWidth - 330.dp))
            } else {
                Modifier.padding(top = maxOf(56.dp, maxHeight * .085f))
                    .widthIn(max = 420.dp).fillMaxWidth(if (compact) .72f else .81f)
            }
            MarketTitle(scroll, Modifier.align(Alignment.TopCenter).then(title)
                .heightIn(max = maxHeight * .15f))

            val choosePool = { if (ready()) panel = if (book.pools.isEmpty()) Panel.Add else Panel.Choose }
            val adjust = { edit(if (plan == null) Panel.Edit else Panel.Plan) }
            val start = {
                if (ready()) {
                    when (lobby.action) {
                        FamilyLobby.Action.Create -> panel = Panel.Add
                        FamilyLobby.Action.Add, FamilyLobby.Action.Review -> panel = Panel.Edit
                        FamilyLobby.Action.Draw, FamilyLobby.Action.Continue -> enter(false)
                    }
                }
            }
            Column(
                Modifier.align(Alignment.BottomCenter).widthIn(max = if (wide) 860.dp else 480.dp)
                    .fillMaxWidth().padding(horizontal = 18.dp)
                    .padding(bottom = if (compact) 8.dp else 20.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                PoolIndicator(scroll, book.pages.size)
                Spacer(Modifier.height(10.dp))
                if (wide) {
                    // 横屏给摊位让出中段，搭配条与主按钮并排。
                    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.weight(.58f)) {
                            MarketBar(scroll, lobby, settled, compact, choosePool, adjust)
                        }
                        Spacer(Modifier.width(8.dp))
                        Box(Modifier.weight(.42f)) {
                            LacquerButton(lobby.action.label, compact, settled, start)
                        }
                    }
                } else {
                    MarketBar(scroll, lobby, settled, compact, choosePool, adjust)
                    Spacer(Modifier.height(if (compact) 12.dp else 18.dp))
                    LacquerButton(lobby.action.label, compact, settled, start)
                }
            }
        }
    }

    when (panel) {
        Panel.Plan -> if (plan != null) PlanSheet(plan, dismiss) { preset, counts ->
            publish(lobby.configure(preset, counts))
            dismiss()
        }
        Panel.Pending -> PendingSheet(pool.name, dismiss) { dismiss(); enter(false) }
        Panel.Settings -> QualitySheet(book.quality, dismiss,
            { publish(lobby.save(book.copy(quality = it))) }, { dismiss(); report() })
        Panel.Choose -> SelectSheet(book, current, dismiss,
            { index -> dismiss(); move(scroll.value.select(index)) }, { panel = Panel.Add })
        Panel.Add, Panel.Edit -> {
            val index = if (panel == Panel.Add) book.pools.size else current
            EditSheet(book, index, lobby.catalog, dismiss) { saveAndSelect(book.save(index, it)) }
        }
        null -> Unit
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
