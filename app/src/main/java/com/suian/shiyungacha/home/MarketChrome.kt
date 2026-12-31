package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.*
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.roundToInt
import kotlin.math.sin

@Composable
internal fun MarketTool(symbol: Symbol, label: String, enabled: Boolean, click: () -> Unit) {
    val gear = symbol == Symbol.Gear
    val shape = RoundedCornerShape(50)
    Row(Modifier.height(49.dp).widthIn(min = 49.dp).clip(shape)
        .background(Color(0xB20A211F))
        .border(1.dp, Gold.copy(alpha = .34f), shape)
        .clickable(enabled = enabled, role = Role.Button, onClick = click)
        .semantics { if (gear) contentDescription = label }
        .padding(horizontal = if (gear) 0.dp else 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center) {
        Mark(symbol, Gold, if (gear) 27.dp else 19.dp)
        if (!gear) {
            Spacer(Modifier.width(6.dp))
            Text(label, style = goldText(16), maxLines = 1)
        }
    }
}

// 两端的字标原位不动。柱灯到达画面中央时收近、抬高，字底压一层暗金。
private fun crossing(position: Float): Float {
    val wave = sin((position % 1f) * PI).toFloat()
    return wave * wave
}

@Composable
internal fun MarketTitle(scroll: State<MarketScroll>, modifier: Modifier) {
    Box(modifier.graphicsLayer {
        val p = scroll.value.position
        val near = crossing(p)
        translationX = -6.dp.toPx() * sin(2 * PI * (p % 1f)).toFloat()
        translationY = -6.dp.toPx() * near
        scaleX = 1f - .055f * near
        scaleY = scaleX
    }) {
        // 影和流光分层，扫光仅染字面，灯笼上的深色轮廓不一起变亮。
        Image(painterResource(R.drawable.wordmark), null,
            modifier = Modifier.matchParentSize().graphicsLayer {
                alpha = .92f * crossing(scroll.value.position)
                translationY = 2.dp.toPx()
            },
            colorFilter = ColorFilter.tint(Color(0xFF482005)), contentScale = ContentScale.Fit)
        Image(painterResource(R.drawable.wordmark), "食运降临", contentScale = ContentScale.Fit,
            modifier = Modifier.fillMaxWidth().graphicsLayer {
                compositingStrategy = if (scroll.value.position % 1f > 0f)
                    CompositingStrategy.Offscreen else CompositingStrategy.Auto
            }.drawWithContent {
                drawContent()
                val phase = scroll.value.position % 1f
                if (phase > 0f) {
                    val x = size.width * (1.28f - 1.56f * phase)
                    val band = size.width * .23f
                    drawRect(Brush.linearGradient(
                        0f to Color.Transparent, .40f to Color(0x38FFF2BF),
                        .58f to Color(0x98FFFFEC), 1f to Color.Transparent,
                        start = Offset(x - band, 0f), end = Offset(x + band, size.height * .42f)
                    ), blendMode = BlendMode.SrcAtop)
                }
            })
    }
}

private val LacquerGreen = Color(0xEA0E302F)
private val RailShape = RoundedCornerShape(18.dp)

@Composable
internal fun MarketFront(home: HomeControl, scroll: State<MarketScroll>, enabled: Boolean, jump: (Int) -> Unit) {
    val book = home.book
    val active = book.active
    val pending = remember(active?.id, home.revision) {
        active?.let { home.room?.pending(it.id) }.orEmpty()
    }
    val older = remember(book.oldMenus, home.revision) {
        book.oldMenus.firstOrNull { !home.room?.pending(it.id).isNullOrEmpty() }
    }
    BoxWithConstraints(Modifier.fillMaxSize().safeDrawingPadding()) {
        val wide = maxWidth > maxHeight && maxWidth >= 540.dp
        val compact = maxHeight < 635.dp
        val inset = if (maxWidth < 355.dp) 10.dp else 16.dp
        val column = if (wide) .55f else 1f
        val title = if (wide) Modifier.align(Alignment.CenterStart).fillMaxWidth(.42f)
            .heightIn(max = maxHeight * .32f)
        else Modifier.align(Alignment.TopCenter).padding(top = if (compact) 62.dp else maxOf(74.dp, maxHeight * .092f))
            .widthIn(max = 396.dp).fillMaxWidth(if (compact) .68f else .80f).heightIn(max = maxHeight * .15f)
        MarketTitle(scroll, title)
        Row(Modifier.align(Alignment.TopCenter).widthIn(max = 650.dp).fillMaxWidth()
            .padding(horizontal = inset, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(6.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).height(49.dp).clip(RailShape).background(LacquerGreen)
                .border(1.dp, Gold.copy(.38f), RailShape).padding(horizontal = 3.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Meal.entries.forEach { meal ->
                    val chosen = meal == book.meal
                    Box(Modifier.weight(1f).fillMaxHeight().clip(RoundedCornerShape(15.dp))
                        .clickable(enabled, role = Role.Tab) { jump(meal.ordinal) }
                        .semantics { selected = chosen }
                        .padding(vertical = 4.dp).background(if (chosen) Gold else Color.Transparent, RoundedCornerShape(14.dp)),
                        contentAlignment = Alignment.Center) {
                        Text(meal.title, style = if (chosen) ink(17) else goldText(16), maxLines = 1)
                    }
                }
            }
            if (home.room != null) MarketTool(Symbol.Journal, "食记", enabled, home::journal)
            MarketTool(Symbol.Gear, "设置", enabled) { home.show(ExtraSheet.Settings) }
        }

        Column(Modifier.align(if (wide) Alignment.BottomEnd else Alignment.BottomCenter)
            .fillMaxWidth(column).widthIn(max = 480.dp).heightIn(max = (maxHeight - 62.dp).coerceAtLeast(80.dp))
            .verticalScroll(rememberScrollState(), reverseScrolling = true)
            .padding(horizontal = inset).padding(top = 6.dp, bottom = if (compact) 10.dp else 23.dp)
            .graphicsLayer { alpha = 1f - .94f * (abs(scroll.value.position - book.meal.ordinal) * 2.8f).coerceIn(0f, 1f) },
            verticalArrangement = Arrangement.spacedBy(if (compact) 6.dp else 10.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            val draft = book.latestDraft
            if (draft != null || book.oldMenus.isNotEmpty()) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(6.dp, Alignment.CenterHorizontally)) {
                    if (draft != null) {
                        val name = if (draft.menu.id == active?.id || active == null) "" else " · " + draft.menu.name
                        SmallMarketAction("继续编辑" + name, enabled, Modifier.weight(1f, fill = false)) { home.edit(draft.menu.id) }
                    }
                    if (book.oldMenus.isNotEmpty()) {
                        SmallMarketAction(if (older == null) "旧版菜单" else "旧版菜单 · 有待选", enabled) {
                            home.show(ExtraSheet.Archive)
                        }
                    }
                }
            }
            if (active != null) {
                if (active.presets.isNotEmpty() && active.dishes.isNotEmpty()) {
                    key(active.id) {
                        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            SmallMarketAction("任选一份", enabled, chosen = active.selected == null) { home.preset(null) }
                            active.presets.forEach { combo ->
                                SmallMarketAction(combo.name, enabled, chosen = active.selected == combo.name) { home.preset(combo.name) }
                            }
                        }
                    }
                }
                Row(Modifier.fillMaxWidth().clip(RailShape).background(LacquerGreen)
                    .border(1.dp, Gold.copy(.48f), RailShape), verticalAlignment = Alignment.CenterVertically) {
                    Row(Modifier.weight(1f).heightIn(min = 58.dp).clickable(enabled, role = Role.Button) { home.edit() }
                        .padding(start = 14.dp, end = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                        Mark(Symbol.Pen, Gold, 19.dp)
                        Spacer(Modifier.width(7.dp))
                        Text(active.name, Modifier.weight(1f, fill = false), style = goldText(17),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(" · " + active.dishes.size + " 道", style = goldText(15), maxLines = 1)
                    }
                    Box(Modifier.width(1.dp).height(23.dp).background(Gold.copy(.44f)))
                    Row(Modifier.heightIn(min = 58.dp).clickable(enabled, role = Role.Button, onClick = home::measure)
                        .padding(horizontal = 14.dp), verticalAlignment = Alignment.CenterVertically) {
                        val paused = active.id in book.tuning
                        Column(horizontalAlignment = Alignment.End, modifier = Modifier.widthIn(max = 144.dp)) {
                            Text(if (paused) "继续调量" else "抽 " + active.defaultCombination.portions + " 份",
                                style = goldText(18), maxLines = 1)
                            if (!paused) active.defaultCombination.budgetFen?.let {
                                Text("不超过 " + formatFen(it), style = goldText(14),
                                    maxLines = 1, overflow = TextOverflow.Ellipsis)
                            }
                        }
                        Spacer(Modifier.width(7.dp))
                        Mark(Symbol.Down, Gold, 13.dp)
                    }
                }
                if (pending.isNotEmpty()) {
                    Row(Modifier.fillMaxWidth().clip(RailShape).background(LacquerGreen)
                        .padding(start = 14.dp, end = 2.dp), verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f).padding(vertical = 7.dp)) {
                            Text(pending.joinToString("、"), style = goldText(17), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            Text("待选 · 共 " + pending.size + " 份", style = goldText(14))
                        }
                        Text("放弃这餐", Modifier.clickable(enabled, role = Role.Button) { home.discard(active.id) }
                            .padding(horizontal = 12.dp, vertical = 15.dp), style = goldText(15))
                    }
                }
            }
            if (pending.isNotEmpty()) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(5.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    SmallMarketAction(if (active?.dishes.isNullOrEmpty()) "去挑菜" else "另抽一餐", enabled) { home.start() }
                    Box(Modifier.weight(1f)) { LacquerButton("接着选", compact, enabled) { home.resume() } }
                }
            } else {
                LacquerButton(book.action, compact, enabled, home::start)
            }
        }
    }
}

@Composable
private fun SmallMarketAction(label: String, enabled: Boolean, modifier: Modifier = Modifier,
                              chosen: Boolean = false, onTap: () -> Unit) {
    Box(modifier.heightIn(min = 48.dp).clip(RoundedCornerShape(24.dp))
        .background(if (chosen) Gold else LacquerGreen)
        .border(1.dp, Gold.copy(.54f), RoundedCornerShape(24.dp))
        .clickable(enabled, role = Role.Button, onClick = onTap)
        .semantics { if (chosen) selected = true }.padding(horizontal = 14.dp),
        contentAlignment = Alignment.Center) {
        Text(label, style = if (chosen) ink(16) else goldText(16), maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

@Composable
internal fun NoticeBar(notice: HomeNotice) {
    Box(Modifier.fillMaxWidth().safeDrawingPadding().padding(top = 66.dp, start = 12.dp, end = 12.dp),
        contentAlignment = Alignment.TopCenter) {
        Row(Modifier.clip(RailShape).background(Ink).padding(start = 16.dp, end = 4.dp)
            .heightIn(min = 52.dp).semantics { liveRegion = LiveRegionMode.Polite },
            verticalAlignment = Alignment.CenterVertically) {
            Text(notice.label, Modifier.weight(1f, fill = false).padding(end = 12.dp), style = goldText(16))
            if (notice.undo != null) Text("撤销", Modifier.clickable(role = Role.Button, onClick = notice.undo)
                .padding(horizontal = 16.dp, vertical = 14.dp), style = goldText(18))
        }
    }
}
