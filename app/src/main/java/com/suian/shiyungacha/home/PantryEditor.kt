package com.suian.shiyungacha

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*

internal object Pantry {
    val paper = Color(0xfffffcf4)
    val soft = Color(0xfff6efdf)
    val edge = Color(0xffe4dac5)
    val ink = Color(0xff213d38)
    val hint = Color(0xff706452)
    val seal = Color(0xffa8341e)
    val wash = Color(0xfff9e6d7)
    val red = Color(0xffb93c23)
    val jade = Color(0xff164c46)
    val gilt = Color(0xfffff1ce)
}

private enum class Drawer { MENUS, CHOSEN, WRITE, TAGS, UPDATES, RENAME }

internal val LocalPackLibrary = staticCompositionLocalOf { PackLibrary() }

@Composable
internal fun PantryEditor(
    draft: EditBasket, menus: List<MealMenu>, selectedId: String?,
    saved: Boolean, adding: Boolean, actions: PickerActions, transfer: MenuTransfer, home: HomeControl,
    openMarket: (() -> Unit)?,
) = key(draft.menu.id) {
    val menu = draft.menu
    val library = LocalPackLibrary.current
    val stock = remember(menu, draft.fields, library) { menu.stock(draft.looseDishes(), library) }
    val picked = remember(menu.dishes) { menu.dishes.mapTo(mutableSetOf()) { it.id } }
    val book = home.book
    val hasUpdates = remember(book, library) { book.hasDishUpdates(library) }
    var filters by remember { mutableStateOf(emptyMap<String, String>()) }
    var drawer by rememberSaveable { mutableStateOf<Drawer?>(null) }
    var conflict by rememberSaveable { mutableStateOf<String?>(null) }
    val updates = { drawer = Drawer.UPDATES }
    val tags = { drawer = Drawer.TAGS }
    val close = { drawer = null }
    val hand = { drawer = Drawer.WRITE }
    val save: (Boolean) -> Unit = { draw ->
        val duplicate = menus.any { it.id != menu.id && it.name == menu.name && it.meal == menu.meal }
        val old = menus.firstOrNull { it.id == menu.id }
        if (!menu.name.hasVisibleName() || (duplicate && old?.name != menu.name)) drawer = Drawer.RENAME
        else actions.save(draw)
    }
    // 键盘弹出时把空间留给搜索结果，收起后恢复菜单管理与保存操作。
    @OptIn(ExperimentalLayoutApi::class)
    val typing = drawer == null && WindowInsets.isImeVisible
    // 透明状态栏和三键导航都使用白图标，纸色只铺在安全区内。
    Column(Modifier.fillMaxSize().background(Pantry.jade).safeDrawingPadding().imePadding().background(Pantry.paper)) {
        if (!typing) PantryRoof(menu, draft.hasInput, actions.back, { drawer = Drawer.MENUS }, hand,
            hasUpdates, updates)
        Box(Modifier.weight(1f)) {
            PickerBrowse(stock, picked, menu.categories, filters, { filters = it }, typing, tags,
                facets = menu.tagFacets()) { dish ->
                val next = draft.pickDish(dish, library)
                if (next == null) conflict = dish.id else actions.change(next)
            }
        }
        if (!typing) PantryFoot(picked.size, draft.plan.counts.values.sum().coerceAtLeast(1), adding,
            { drawer = Drawer.CHOSEN }, actions.plan, save, openMarket)
    }
    conflict?.let { id ->
        stock.find { it.id == id }?.let { dish ->
            MenuEditorName("更换菜名", dish.name, { conflict = null },
                issue = "菜单里已有「${dish.name}」，换个菜名再加入") { name ->
                val next = draft.pickDish(dish, library, name)
                if (next != null) {
                    actions.change(next)
                    conflict = null
                }
                next != null
            }
        }
    }
    when (drawer) {
        Drawer.MENUS -> MenuEditorList(menu, menus, selectedId, saved, adding, actions, transfer, close,
            { drawer = Drawer.RENAME }, tags, hasUpdates, updates) { close(); home.show(ExtraSheet.Prices) }
        Drawer.RENAME -> MenuEditorName("菜单名称", menu.name, { drawer = Drawer.MENUS }) { input ->
            val next = menu.renameMenu(input, menus)
            if (next != null) {
                actions.change(draft.copy(menu = next))
                close()
            }
            next != null
        }
        Drawer.CHOSEN -> PantryChosen(menu, close,
            remove = { actions.change(draft.toggleDish(it)) },
            duplicate = { actions.change(draft.copyDish(it)); hand() },
            edit = {
                if (draft.editingId != it.id) actions.change(draft.writeDish(it))
                hand()
            })
        Drawer.TAGS -> TagManager(home, close)
        Drawer.UPDATES -> DishUpdates(home, library, close)
        Drawer.WRITE -> PantryWriting(draft, actions.change, home, hasUpdates,
            close = { drawer = if (draft.editingId != null) Drawer.CHOSEN else null },
            accept = { next, more ->
                actions.change(next)
                filters = emptyMap()
                if (!more) drawer = if (draft.editingId != null || draft.dishInput().copied) Drawer.CHOSEN else null
            })
        null -> Unit
    }
}

@Composable
private fun PantryRoof(
    menu: MealMenu, writing: Boolean, back: () -> Unit, menus: () -> Unit, hand: () -> Unit,
    hasUpdates: Boolean, updates: () -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxWidth().clipToBounds().background(Pantry.jade)) {
        val small = maxWidth <= 360.dp
        // 月亮移到标题和操作之间，两端压暗，避免亮色画面吞掉文字或铃铛。
        Image(painterResource(R.drawable.pantry_river), null,
            Modifier.matchParentSize().offset(x = -(maxWidth * .13f)),
            contentScale = ContentScale.FillBounds, alpha = .76f)
        Box(Modifier.matchParentSize().background(Brush.horizontalGradient(
            .32f to Pantry.jade.copy(.88f), .51f to Pantry.jade.copy(.12f),
            .66f to Pantry.jade.copy(.65f), .86f to Pantry.jade)))
        Row(Modifier.fillMaxWidth().heightIn(min = if (small) 76.dp else 84.dp).padding(end = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(48.dp).clickable(role = Role.Button, onClick = back)
                .semantics { contentDescription = "返回" }, contentAlignment = Alignment.Center) {
                Box(Modifier.rotate(90f)) { Mark(Symbol.Down, Pantry.gilt, 24.dp) }
            }
            Column(Modifier.weight(1f).clickable(role = Role.Button, onClickLabel = "管理菜单", onClick = menus)
                .padding(vertical = 6.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("${menu.meal.title}菜单", Modifier.weight(1f, fill = false),
                        style = ink(if (small) 20 else 24, Pantry.gilt), maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.width(8.dp))
                    Text("食\n运", Modifier.background(Pantry.red, RoundedCornerShape(3.dp))
                        .padding(3.dp, 2.dp).clearAndSetSemantics {}, style = ink(10, Pantry.gilt),
                        lineHeight = 11.sp)
                }
                Row(verticalAlignment = Alignment.CenterVertically) {
                    val caption = menu.name.takeUnless { it.isBlank() || it == "${menu.meal.title}菜单" } ?: "菜单管理"
                    Text(caption, Modifier.widthIn(max = 142.dp).weight(1f, false),
                        color = Pantry.gilt, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Spacer(Modifier.width(6.dp))
                    Mark(Symbol.Down, Pantry.gilt, 16.dp)
                }
            }
            PantryUpdateBell(hasUpdates, updates)
            Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = hand),
                contentAlignment = Alignment.Center) {
                Row(Modifier.background(Pantry.gilt, CircleShape)
                    .padding(horizontal = if (small) 9.dp else 12.dp, vertical = 6.dp),
                    verticalAlignment = Alignment.CenterVertically) {
                    if (writing) Mark(Symbol.Pen, Pantry.jade, 16.dp)
                    else Box(Modifier.rotate(45f)) { Mark(Symbol.Close, Pantry.jade, 18.dp) }
                    Spacer(Modifier.width(3.dp))
                    Text(if (writing) "继续编辑" else "添加菜品", style = ink(if (small) 15 else 16, Pantry.jade))
                }
            }
        }
    }
}

@Composable
internal fun PantryUpdateBell(pending: Boolean, open: () -> Unit) {
    Box(Modifier.size(48.dp).clip(CircleShape).clickable(role = Role.Button, onClick = open)
        .semantics {
            contentDescription = "餐品更新"
            if (pending) stateDescription = "有待确认的更新"
        }, contentAlignment = Alignment.Center) {
        Canvas(Modifier.size(36.dp).background(Color(0xff103f3a), CircleShape)
            .border(1.dp, Pantry.gilt.copy(.42f), CircleShape).padding(7.dp)) {
            scale(size.width / 24f, size.height / 24f, Offset.Zero) {
                drawPath(Path().apply {
                    moveTo(4f, 17f); lineTo(20f, 17f)
                    cubicTo(18f, 14f, 18f, 13f, 18f, 9f)
                    cubicTo(18f, 1f, 6f, 1f, 6f, 9f)
                    cubicTo(6f, 13f, 6f, 14f, 4f, 17f); close()
                    moveTo(10f, 20f); quadraticTo(12f, 23f, 14f, 20f)
                    moveTo(12f, 2f); lineTo(12f, 3f)
                }, Pantry.gilt, style = Stroke(1.8f, cap = StrokeCap.Round))
            }
        }
        if (pending) Box(Modifier.offset(11.dp, (-11).dp).size(11.dp).background(Color(0xffff6046), CircleShape)
            .border(1.dp, Pantry.jade, CircleShape))
    }
}

@Composable
private fun PantryFoot(
    selected: Int, amount: Int, adding: Boolean, chosen: () -> Unit, plan: () -> Unit, save: (Boolean) -> Unit,
    openMarket: (() -> Unit)?,
) {
    PantryRule()
    Column(Modifier.padding(horizontal = 14.dp).padding(bottom = 12.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Row(Modifier.heightIn(min = 48.dp).clickable(enabled = selected > 0, role = Role.Button, onClick = chosen)
                .semantics { liveRegion = LiveRegionMode.Polite }, verticalAlignment = Alignment.CenterVertically) {
                Mark(Symbol.Journal, Pantry.jade, 21.dp)
                Text(" 已选 ", style = ink(15, Pantry.ink))
                Text("$selected", style = ink(18, Pantry.jade))
                Text(" 道 ", style = ink(15, Pantry.ink))
                Box(Modifier.rotate(180f)) { Mark(Symbol.Down, Pantry.hint, 17.dp) }
            }
            if (openMarket != null) {
                BoxWithConstraints(Modifier.weight(1f).heightIn(min = 48.dp)
                    .clickable(role = Role.Button, onClick = openMarket)
                    .semantics { contentDescription = "餐品市场" }, contentAlignment = Alignment.Center) {
                    Text(if (maxWidth < 84.dp) "市场" else "餐品市场",
                        Modifier.background(Pantry.soft, CircleShape).padding(horizontal = 9.dp, vertical = 5.dp),
                        style = ink(15, Pantry.jade), maxLines = 1)
                }
            }
            Row(Modifier.heightIn(min = 48.dp).clickable(enabled = !adding && selected > 0,
                role = Role.Button, onClick = plan), verticalAlignment = Alignment.CenterVertically) {
                Text("本次抽 ", color = Pantry.ink, fontSize = 15.sp)
                Text("$amount", style = ink(18, Pantry.jade))
                Text(" 份 ", color = Pantry.ink, fontSize = 15.sp)
                if (!adding) Box(Modifier.rotate(-90f)) { Mark(Symbol.Down, Pantry.hint, 17.dp) }
            }
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (adding) PantryButton("保存并返回", Modifier.weight(1f), primary = true) { save(false) }
            else {
                PantryButton("仅保存", Modifier.weight(1f)) { save(false) }
                PantryButton("保存并开抽", Modifier.weight(1.6f), primary = true, enabled = selected > 0) { save(true) }
            }
        }
    }
}

@Composable
internal fun PantryRule() = Box(Modifier.fillMaxWidth().height(1.dp).background(Pantry.edge))

@Composable
internal fun PantryButton(
    label: String, modifier: Modifier, primary: Boolean = false, enabled: Boolean = true, action: () -> Unit,
) {
    val shape = RoundedCornerShape(13.dp)
    val fill = when {
        !enabled -> Color(0xffe4dccb)
        primary -> Pantry.red
        else -> Pantry.soft
    }
    val color = when {
        !enabled -> Pantry.hint
        primary -> Pantry.gilt
        else -> Pantry.ink
    }
    Box(modifier.heightIn(min = 48.dp).clip(shape).background(fill)
        .border(1.dp, if (primary && enabled) Color(0xff932f1a) else Pantry.edge, shape)
        .clickable(enabled, role = Role.Button, onClick = action).padding(6.dp),
        contentAlignment = Alignment.Center) {
        Text(label, fontSize = 16.sp, color = color, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)
    }
}
