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

@Composable
internal fun MarketBar(
    scroll: State<MarketScroll>, lobby: FamilyLobby, settled: Boolean, compact: Boolean,
    choosePool: () -> Unit, adjust: () -> Unit,
) {
    val book = lobby.book
    val plan = lobby.plan
    if (book.pools.isEmpty()) {
        Row(Modifier.fillMaxWidth().heightIn(min = 52.dp).clearAndSetSemantics {
            contentDescription = "${book.active.meal.title}场景，左右滑动切换三餐"
        }, horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            val selected = scroll.value.position.roundToInt().coerceIn(book.pages.indices)
            val meal = book.pages[selected].meal
            Mark(when (meal) {
                Meal.BREAKFAST -> Symbol.Sunrise
                Meal.LUNCH -> Symbol.Sun
                Meal.DINNER -> Symbol.Moon
            }, Gold, 24.dp)
            Spacer(Modifier.width(8.dp))
            Text(meal.title, style = goldText(22))
            Text("  ·  ", style = goldText(18))
            Text(if (lobby.catalog.isEmpty()) "写下爱吃的菜" else "选菜或手写菜名", style = goldText(16))
        }
        return
    }
    val shape = RoundedCornerShape(18.dp)
    Row(Modifier.fillMaxWidth().height(if (compact) 52.dp else 60.dp).clip(shape)
        .background(Color(0xDC0F2927))
        .border(1.dp, Gold.copy(alpha = .42f), shape),
        verticalAlignment = Alignment.CenterVertically) {
        Box(Modifier.weight(if (plan == null) 1f else .66f).fillMaxHeight()
            .clickable(enabled = settled, role = Role.Button, onClickLabel = "选择奖池", onClick = choosePool)
            .semantics {
                contentDescription = book.active.name
                stateDescription = if (book.preview) "场景预览，尚未建池"
                    else "第 ${book.page + 1} 个奖池，共 ${book.pools.size} 个"
                liveRegion = LiveRegionMode.Polite
            }) {
            PoolNames(scroll, book.pages)
        }
        Box(Modifier.width(1.dp).height(26.dp).background(Gold.copy(alpha = .5f)))
        Row(Modifier.weight(1f).fillMaxHeight()
            .clickable(enabled = settled, role = Role.Button, onClick = adjust)
            .padding(horizontal = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.Center) {
            if (book.preview || lobby.action == FamilyLobby.Action.Review) {
                Text(if (book.preview) "尚未建池" else "旧版预设", style = goldText(18), maxLines = 1)
            } else if (plan == null) {
                Mark(Symbol.Pen, Gold, 22.dp)
                Spacer(Modifier.width(8.dp))
                Text("编辑奖池", style = goldText(19), maxLines = 1)
            } else {
                Text("搭配", style = goldText(15).copy(color = Color(0xFFEAC38A)), maxLines = 1)
                Spacer(Modifier.width(6.dp))
                // 离开本页时隐去其搭配，等新奖池停稳再显示，不把旧份数挂在邻摊上。
                Row(Modifier.weight(1f, fill = false).graphicsLayer {
                    alpha = (1f - 3f * abs(scroll.value.position - book.page)).coerceIn(0f, 1f)
                }, verticalAlignment = Alignment.CenterVertically) {
                    val empty = book.active.dishes.isEmpty()
                    val name = if (empty) "暂无菜品" else plan.choice
                    Text(name, Modifier.weight(1f, fill = false), style = goldText(18),
                        maxLines = 1, overflow = TextOverflow.Ellipsis)
                    if (!empty && name != plan.drawCount) {
                        Text("·", Modifier.padding(horizontal = 4.dp), style = goldText(14))
                        Text(plan.drawCount, style = goldText(16), maxLines = 1)
                    }
                }
                Spacer(Modifier.width(6.dp))
                Mark(Symbol.Down, Gold, 14.dp)
            }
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

/** 指示条两端分别跟随快、慢曲线；超过五个奖池时让圆点从两端渐入渐出。 */
@Composable
internal fun PoolIndicator(scroll: State<MarketScroll>, count: Int) {
    val slots = minOf(5, count)
    Canvas(Modifier.size((22 + (slots - 1) * 19).dp, 6.dp)) {
        val position = scroll.value.position
        val start = (position - 2).coerceIn(0f, (count - slots).toFloat())
        val step = 19.dp.toPx()
        val x0 = center.x - (start + (slots - 1) * .5f) * step
        val stroke = size.height
        for (index in start.toInt()..minOf(count - 1, start.toInt() + slots)) {
            val visibility = minOf(index - start + 1f, start + slots - index).coerceIn(0f, 1f)
            drawCircle(Gold.copy(alpha = .55f * visibility), stroke * .5f * visibility,
                Offset(x0 + step * index, center.y))
        }
        val t = position.coerceIn(0f, (count - 1).toFloat()) % 1f
        val length = 6.dp.toPx() + step * t * (1f - t)
        val x = x0 + step * position
        val left = Offset(x - length, center.y)
        val right = Offset(x + length, center.y)
        drawLine(Color(0x60552307), left, right, stroke + 1.5.dp.toPx(), StrokeCap.Round)
        drawLine(Gold, left, right, stroke, StrokeCap.Round)
    }
}

private fun poolTypeSize(name: String) = if (name.length > 4) 18 else 23

@Composable
internal fun PoolNames(scroll: State<MarketScroll>, pools: List<Pool>) {
    val nearest by remember(scroll) { derivedStateOf { scroll.value.position.roundToInt() } }
    // 用整本菜单定槽宽，邻页名称长短不同也不会挤动箭头。
    val labelSize = remember(pools) { pools.maxOf { it.name.length * poolTypeSize(it.name) }.sp }
    val slot = with(LocalDensity.current) { labelSize.toDp() } + 4.dp
    Row(Modifier.fillMaxSize().padding(horizontal = 5.dp).clearAndSetSemantics {},
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center) {
        BoxWithConstraints(Modifier.weight(1f, fill = false).width(slot).fillMaxHeight()
            .graphicsLayer { compositingStrategy = CompositingStrategy.Offscreen }
            .drawWithCache {
                // 半程两行中心在 26% / 74%，仅槽口边缘快速渐隐，上沿略暗。
                val mask = Brush.verticalGradient(
                    0f to Color.Transparent, .06f to Color(0xC4FFFFFF),
                    .18f to Color(0xD8FFFFFF), .36f to Color.White,
                    .91f to Color.White, .95f to Color(0xD8FFFFFF), 1f to Color.Transparent
                )
                onDrawWithContent {
                    drawContent()
                    drawRect(mask, blendMode = BlendMode.DstIn)
                }
            }) {
            for (index in maxOf(0, nearest - 1)..minOf(pools.lastIndex, nearest + 1)) {
                val name = pools[index].name
                val typeSize = with(LocalDensity.current) {
                    ((maxWidth - 1.dp) / name.length.coerceAtLeast(1)).toSp().value.toInt()
                        .coerceIn(15, poolTypeSize(name))
                }
                key(index) {
                    Box(Modifier.fillMaxSize().graphicsLayer {
                        val offset = (index - scroll.value.position).coerceIn(-1f, 1f)
                        val depth = abs(offset)
                        translationY = size.height * .48f * offset
                        cameraDistance = 280.dp.toPx()
                        rotationX = -64f * offset
                        scaleX = 1f - .1f * depth
                        alpha = 1f - depth * depth * depth * depth
                    }, contentAlignment = Alignment.Center) {
                        Text(name, style = goldText(typeSize),
                            maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }
        }
        // 固定箭头与外层整格热区对齐，不参与滚动。
        Spacer(Modifier.width(4.dp))
        Mark(Symbol.Down, Gold, 14.dp)
    }
}
