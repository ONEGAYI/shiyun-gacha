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
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.graphics.Color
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

private enum class Drawer { MENUS, CHOSEN, WRITE, CATEGORIES, RENAME }

internal val LocalPackLibrary = staticCompositionLocalOf { PackLibrary() }

@Composable
internal fun PantryEditor(
    draft: EditBasket, catalog: List<Food>, menus: List<MealMenu>, selectedId: String?,
    saved: Boolean, adding: Boolean, actions: PickerActions, transfer: MenuTransfer,
) = key(draft.menu.id) {
    val menu = draft.menu
    val images = rememberModelPreviews(catalog)
    val library = LocalPackLibrary.current
    val stock = remember(menu, catalog, draft.fields, library) { menu.stock(catalog, draft.looseDishes(), library) }
    val picked = remember(menu.dishes) { menu.dishes.mapTo(mutableSetOf()) { it.id } }
    var filters by remember { mutableStateOf(emptyMap<PickerAxis, String>()) }
    var drawer by rememberSaveable { mutableStateOf<Drawer?>(null) }
    val close = { drawer = null }
    val hand = { drawer = Drawer.WRITE }
    val save: (Boolean) -> Unit = { draw ->
        val duplicate = menus.any { it.id != menu.id && it.name == menu.name && it.meal == menu.meal }
        val old = menus.firstOrNull { it.id == menu.id }
        if (!menu.name.hasVisibleName() || (duplicate && old?.name != menu.name)) drawer = Drawer.RENAME
        else actions.save(draw)
    }
    // 透明状态栏和三键导航都使用白图标，纸色只铺在安全区内。
    Column(Modifier.fillMaxSize().background(Pantry.jade).safeDrawingPadding().background(Pantry.paper)) {
        PantryRoof(menu, draft.hasInput, actions.back, { drawer = Drawer.MENUS }, hand)
        Box(Modifier.weight(1f)) {
            PickerBrowse(stock, images, picked, menu.categories, filters, { filters = it },
                { drawer = Drawer.CATEGORIES }) { actions.change(draft.toggleDish(it)) }
        }
        PantryFoot(picked.size, draft.plan.counts.values.sum().coerceAtLeast(1), adding,
            { drawer = Drawer.CHOSEN }, actions.plan, save)
    }
    when (drawer) {
        Drawer.MENUS -> MenuEditorList(menu, menus, selectedId, saved, adding, actions, transfer, close,
            rename = { drawer = Drawer.RENAME }, categories = { drawer = Drawer.CATEGORIES })
        Drawer.RENAME -> MenuEditorName("菜单名称", menu.name, { drawer = Drawer.MENUS }) { input ->
            val next = menu.renameMenu(input, menus)
            if (next != null) {
                actions.change(draft.copy(menu = next))
                close()
            }
            next != null
        }
        Drawer.CHOSEN -> PantryChosen(menu, images, close,
            remove = { actions.change(draft.toggleDish(it)) },
            edit = {
                if (draft.editingId != it.id) actions.change(draft.writeDish(it))
                hand()
            })
        Drawer.CATEGORIES -> MenuEditorCategories(draft, close) { next ->
            val group = filters[PickerAxis.GROUP]
            if (group != null && next.menu.categories.none { it.id == group }) {
                filters = filters - PickerAxis.GROUP
            }
            actions.change(next)
        }
        Drawer.WRITE -> PantryWriting(draft, actions.change,
            close = { drawer = if (draft.editingId != null) Drawer.CHOSEN else null },
            accept = { next, more ->
                actions.change(next)
                filters = emptyMap()
                if (!more) drawer = if (draft.editingId != null) Drawer.CHOSEN else null
            })
        null -> Unit
    }
}

@Composable
private fun PantryRoof(menu: MealMenu, writing: Boolean, back: () -> Unit, menus: () -> Unit, hand: () -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth().background(Pantry.jade)) {
        val small = maxWidth <= 360.dp
        Image(painterResource(R.drawable.pantry_river), null, Modifier.matchParentSize(), contentScale = ContentScale.FillBounds)
        Row(Modifier.fillMaxWidth().heightIn(min = if (small) 76.dp else 84.dp).padding(end = 12.dp),
            verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(48.dp).clickable(role = Role.Button, onClick = back)
                .semantics { contentDescription = "返回" }, contentAlignment = Alignment.Center) {
                Box(Modifier.rotate(90f)) { Mark(Symbol.Down, Pantry.gilt, 24.dp) }
            }
            Column(Modifier.weight(1f).clickable(role = Role.Button, onClickLabel = "管理菜单", onClick = menus)
                .padding(vertical = 6.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("${menu.meal.title}菜单", style = ink(if (small) 21 else 24, Pantry.gilt))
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
            Box(Modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = hand),
                contentAlignment = Alignment.Center) {
                Row(Modifier.background(Pantry.jade, CircleShape).border(1.dp, Pantry.gilt.copy(.65f), CircleShape)
                    .padding(horizontal = 12.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                    Mark(Symbol.Pen, Pantry.gilt, 16.dp)
                    Text(if (writing) " 续写" else " 手写", style = ink(16, Pantry.gilt))
                }
            }
        }
    }
}

@Composable
private fun PantryFoot(
    selected: Int, amount: Int, adding: Boolean, chosen: () -> Unit, plan: () -> Unit, save: (Boolean) -> Unit,
) {
    PantryRule()
    Column(Modifier.padding(horizontal = 14.dp).padding(bottom = 12.dp)) {
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Row(Modifier.heightIn(min = 48.dp).clickable(enabled = selected > 0, role = Role.Button, onClick = chosen)
                .semantics { liveRegion = LiveRegionMode.Polite }, verticalAlignment = Alignment.CenterVertically) {
                Mark(Symbol.Journal, Pantry.seal, 21.dp)
                Text(" 已选 ", style = ink(15, Pantry.ink))
                Text("$selected", style = ink(18, Pantry.seal))
                Text(" 道 ", style = ink(15, Pantry.ink))
                Box(Modifier.rotate(180f)) { Mark(Symbol.Down, Pantry.hint, 17.dp) }
            }
            Row(Modifier.heightIn(min = 48.dp).clickable(enabled = !adding && selected > 0,
                role = Role.Button, onClick = plan), verticalAlignment = Alignment.CenterVertically) {
                Text("本次抽 ", color = Pantry.ink, fontSize = 15.sp)
                Text("$amount", style = ink(18, Pantry.seal))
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
