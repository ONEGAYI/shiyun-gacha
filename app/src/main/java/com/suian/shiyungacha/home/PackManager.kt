package com.suian.shiyungacha

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.scrollBy
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.boundsInRoot
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.zIndex
import kotlin.math.abs
import kotlin.math.roundToInt

@Composable
internal fun PackManager(
    state: PackTransferState, home: HomeControl, close: () -> Unit, pick: () -> Unit,
    reload: () -> Unit, bundles: Set<BundledPack>, importBundle: (BundledPack) -> Unit,
    apply: () -> Unit, previous: (String) -> Unit, adjust: (MealMenu) -> Unit,
) {
    val library = state.library
    val order = state.order
    val scroll = rememberScrollState()
    var selected by rememberSaveable { mutableStateOf<String?>(null) }
    var reviewing by rememberSaveable { mutableStateOf(false) }
    val changes = remember(library, home.book.menus, home.book.archive) {
        if (library == null) emptyList() else home.book.dishUpdates(library)
    }
    // 补包期间不能从菜单预览跳去调整另一套菜单的搭配。
    val canReview = !state.fromMenu && !state.dirty
    if (reviewing && canReview) {
        DishUpdateSheet(home, changes, adjust) { reviewing = false }
        return
    }
    val review: (() -> Unit)? = if (changes.isEmpty() || !canReview) null else { { reviewing = true } }
    val pack = library?.installed?.get(selected)
    if (pack != null && order != null) {
        val view = remember(library, order) { if (state.dirty) library.arranged(order) else library }
        PackDetails(pack, view, order, state.dirty, state::arrange, previous, review) { selected = null }
        return
    }
    Sheet("资源包", close, {
        when {
            state.loadError != null -> PantryButton("重新读取", Modifier.fillMaxWidth(), action = reload)
            state.dirty -> SheetActions(close, "应用更改",
                enabled = library?.damage == null || order?.removeDamaged == true, confirm = apply)
            library?.damage != null -> PantryButton("暂不处理", Modifier.fillMaxWidth(), action = close)
            else -> PantryButton("从手机导入资源包", Modifier.fillMaxWidth(), primary = true, enabled = library != null, action = pick)
        }
    }, scroll) {
        val error = state.loadError
        if (error != null) PantryError(error)
        else if (library == null || order == null) Text("正在打开菜品库…", style = ink(16, Pantry.hint))
        else {
            state.notice?.let {
                Text(it, Modifier.padding(bottom = 7.dp).semantics { liveRegion = LiveRegionMode.Polite },
                    style = ink(16, Pantry.jade))
            }
            state.applyError?.let { PantryError("未应用，仍用原配置。$it") }
            library.damage?.let { damage ->
                UnreadablePacks(damage, order.removeDamaged) {
                    state.arrange(order.copy(removeDamaged = !order.removeDamaged))
                }
            }
            if (state.canOpenMarket) {
                PantryButton("餐品市场", Modifier.fillMaxWidth()) { state.showMarket() }
                SettingNote("已安装 ${library.market.size} 道 · 可按菜下载、更新，或导入离线目录。选进菜单并保存后才能抽到。",
                    Modifier.padding(top = 6.dp, bottom = 10.dp))
            }
            if (review != null) {
                PantryButton("菜单预设更新 · ${changes.size} 道", Modifier.fillMaxWidth().padding(bottom = 6.dp),
                    action = review)
            }
            val removed = library.installed.keys - order.enabled.toSet() - order.disabled.toSet()
            if (removed.isNotEmpty()) Text("待卸载：" + removed.joinToString("、") {
                library.installed.getValue(it).manifest.name
            }, color = Pantry.seal, fontSize = 15.sp)
            val canImportBundles = !state.dirty && bundles.isNotEmpty() && library.damage == null
            if (library.installed.isNotEmpty() || library.damage == null && !state.canOpenMarket) {
                val migration = if (canImportBundles && bundles == BundledPack.legacy.toSet())
                    library.drinksMigrationNote(state.fromMenu) else null
                SettingNote(migration ?: when {
                    library.installed.isEmpty() && bundles.isNotEmpty() ->
                        "可导入随附包，或从手机选择 .sypack 文件。新菜选进菜单并保存后才能抽到。"
                    library.installed.isEmpty() -> "可从手机选择 .sypack 文件。启用后，缺少的餐品会自动恢复。"
                    order.enabled.size > 1 -> "拖动左侧把手调整顺序。多个包有同一路径的文件时，优先用上方的。"
                    else -> "点包名查看菜品和文件来源。停用资源包不会删除菜单里的菜。"
                }, Modifier.padding(bottom = 9.dp))
            }
            if (state.dirty) Text("尚未应用 · 取消可放弃本次调整", style = ink(15, Pantry.seal))
            if (library.installed.isNotEmpty()) {
                PackGroup("已启用", order.enabled.size)
                EnabledPacks(library, order, scroll, state::arrange) { selected = it }
                PackGroup("已停用", order.disabled.size)
                order.disabled.forEach { id ->
                    PackRow(library.installed.getValue(id), null, { selected = id },
                        { state.arrange(order.place(id, 0)) })
                }
            }
            if (canImportBundles) {
                PackGroup("随附资源包", bundles.size)
                bundles.forEach { pack ->
                    PantryButton("导入随附${pack.title}", Modifier.fillMaxWidth().padding(top = 6.dp)) { importBundle(pack) }
                }
            }
        }
    }
}

/** 旧菜单保留导出时的「食运家常」来源，补包时应指出这五道菜现在由谁提供。 */
internal fun PackLibrary.drinksMigrationNote(fromMenu: Boolean = false): String? {
    val base = installed[BundledPack.BASE.id]
    if (base == null && !fromMenu) return null
    val drinks = BundledPack.DRINKS_SOUPS.id
    if (base != null && !PackSchema.meets(base.manifest.version, "1.3.0")) {
        return when (drinks) {
            in order.enabled -> "「饮品与汤」已启用，可以继续替换旧版基础包。"
            in order.disabled -> "饮品和汤已单独成包。请先启用「饮品与汤」并应用更改，再替换基础包。"
            else -> "饮品和汤已单独成包。请先导入并启用「饮品与汤」，再替换基础包。"
        }
    }
    if (drinks in order.enabled) return null
    val moved = "单杯豆浆、咖啡、鲜果燕麦酸奶杯、胡辣汤和紫菜蛋花汤已从「食运家常」移到「饮品与汤」。"
    return if (drinks in order.disabled) moved + "可在「已停用」里启用这个包，再点「应用更改」。"
    else moved + "可在下方导入并启用这个包。"
}

@Composable
private fun UnreadablePacks(damage: PackDamage, removing: Boolean, toggle: () -> Unit) {
    PackGroup(if (removing) "待移除的副本" else "无法读取的副本", damage.failures.size)
    damage.failures.forEach { PantryError(it) }
    Text("其他包仍可用。移除这些副本后才能应用调整或重新导入。下载的原文件、已选菜和食记不变。",
        color = Pantry.ink, fontSize = 16.sp, lineHeight = 23.sp)
    if (damage.recoverable.isNotEmpty()) {
        Text("这些包的上一版会留在「已停用」，需要时可手动启用：",
            Modifier.padding(top = 8.dp), style = ink(16, Pantry.jade))
        damage.recoverable.forEach {
            Text("${it.manifest.label} · ${it.manifest.version}", color = Pantry.ink, fontSize = 15.sp)
        }
    }
    PantryLink(if (removing) "撤销移除" else "移除不可用副本", action = toggle)
    PantryRule()
}

@Composable
private fun PackGroup(title: String, size: Int) {
    Text("$title · $size", Modifier.padding(top = 12.dp, bottom = 6.dp).semantics { heading() },
        style = ink(17, Pantry.jade))
    PantryRule()
}

@Composable
private fun PackDetails(
    pack: ResourcePack, view: PackLibrary, order: PackOrder, dirty: Boolean, arrange: (PackOrder) -> Unit,
    previous: (String) -> Unit, review: (() -> Unit)?, back: () -> Unit,
) {
    val id = pack.manifest.id
    var removing by rememberSaveable(id) { mutableStateOf(false) }
    if (removing) {
        val cancel = { removing = false }
        Sheet("卸载资源包？", cancel, {
            SheetActions(cancel, "确认卸载") { arrange(order.remove(id)); back() }
        }) {
            Text("应用更改后将移除「${pack.manifest.name}」。已选的菜和食记保留；缺少餐品时仍能用菜名签抽取。",
                color = Pantry.ink, fontSize = 16.sp, lineHeight = 23.sp)
        }
        return
    }
    Sheet("资源包详情", back, {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            PantryLink("卸载") { removing = true }
            Spacer(Modifier.weight(1f))
            PantryButton("返回列表", Modifier.weight(2f), primary = true, action = back)
        }
    }) {
        if (dirty) Text("调整后的预览 · 尚未应用", style = ink(15, Pantry.seal))
        PackTitle(pack)
        if (!dirty && view.damage == null && id in view.previous) {
            PantryButton("回退上一版", Modifier.fillMaxWidth()) { previous(id) }
        }
        if (review != null) PantryLink("查看菜单预设更新", Pantry.jade, review)
        val index = order.enabled.indexOf(id)
        if (index >= 0) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Text("第 ${index + 1} 位", Modifier.weight(1f), style = ink(16, Pantry.ink))
                if (index > 0) PantryLink("上移") { arrange(order.place(id, index - 1)) }
                if (index < order.enabled.lastIndex) PantryLink("下移") { arrange(order.place(id, index + 1)) }
            }
        }
        PackContents(view, pack)
    }
}

@Composable
private fun PackRow(
    pack: ResourcePack, rank: Int?, details: () -> Unit, toggle: () -> Unit,
    modifier: Modifier = Modifier, handle: Modifier = Modifier,
) {
    val info = pack.manifest
    Column(modifier.fillMaxWidth()) {
        Row(Modifier.heightIn(min = 76.dp), verticalAlignment = Alignment.CenterVertically) {
            if (rank != null) {
                Column(handle.size(48.dp, 64.dp).semantics { contentDescription = "拖动${info.name}排序，第$rank 位" },
                    horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                    Text(rank.toString(), color = Pantry.hint, fontSize = 14.sp)
                    Canvas(Modifier.padding(top = 4.dp).size(18.dp, 12.dp)) {
                        for (i in 0..2) {
                            val y = size.height * i / 2f
                            drawLine(Pantry.jade, Offset(0f, y), Offset(size.width, y), 2.dp.toPx())
                        }
                    }
                }
            }
            Column(Modifier.weight(1f).heightIn(min = 64.dp)
                .clickable(role = Role.Button, onClickLabel = "查看详情", onClick = details)
                .padding(vertical = 8.dp), verticalArrangement = Arrangement.Center) {
                Text(info.name, style = ink(18, Pantry.ink), maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text(info.version + " · " + info.authors.joinToString("、"), color = Pantry.hint,
                    fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            PantryLink(if (rank == null) "启用" else "停用", action = toggle)
        }
        PantryRule()
    }
}

/** 拖动中仅平移行。手指抬起才修改列表草稿，系统中断手势则恢复原位。 */
internal class PackDrag {
    var from by mutableIntStateOf(-1)
        private set
    var to by mutableIntStateOf(-1)
        private set
    var dy by mutableFloatStateOf(0f)
        private set
    private var height = 0
    private var centers = emptyList<Float>()

    fun begin(index: Int, heights: List<Int>) {
        from = index
        to = index
        height = heights[index]
        var bottom = 0
        centers = heights.map { size ->
            bottom += size
            bottom - size / 2f
        }
        dy = 0f
    }

    fun move(amount: Float) {
        if (from < 0) return
        dy += amount
        to = centers.indices.minBy { i -> abs(centers[i] - centers[from] - dy) }
    }

    fun offset(i: Int) = when {
        i == from -> dy.roundToInt()
        i in (from + 1)..to -> -height
        i in to until from -> height
        else -> 0
    }

    fun finish() { from = -1; to = -1 }
}

@Composable
private fun EnabledPacks(
    library: PackLibrary, order: PackOrder, scroll: ScrollState,
    arrange: (PackOrder) -> Unit, details: (String) -> Unit,
) {
    val ids = order.enabled
    val drag = remember(order) { PackDrag() }
    val rows = remember { mutableMapOf<String, LayoutCoordinates>() }
    val step = with(LocalDensity.current) { 7.dp.toPx() }
    val held = ids.getOrNull(drag.from)
    LaunchedEffect(held) {
        if (held == null) return@LaunchedEffect
        while (scroll.maxValue > 0) {
            withFrameNanos { }
            val row = rows.getValue(held)
            if (!row.isAttached) break
            val viewport = row.parentLayoutCoordinates?.boundsInRoot() ?: break
            val y = row.positionInRoot().y + drag.dy + row.size.height / 2f
            val edge = (row.size.height / 2f).coerceAtMost(scroll.viewportSize * .25f)
            val distance = when {
                y < viewport.top + edge -> -step
                y > viewport.bottom - edge -> step
                else -> continue
            }
            val amount = scroll.scrollBy(distance)
            if (amount != 0f) drag.move(amount)
        }
    }
    ids.forEachIndexed { i, id ->
        key(id) {
            DisposableEffect(id) { onDispose { rows.remove(id) } }
            val selected = held == id
            Box(Modifier.fillMaxWidth().zIndex(if (selected) 1f else 0f)
                .onGloballyPositioned { rows[id] = it }) {
                val handle = Modifier.pointerInput(order) {
                    detectDragGestures(
                        onDragStart = { drag.begin(i, ids.map { rows.getValue(it).size.height }) },
                        onDragCancel = drag::finish,
                        onDragEnd = {
                            if (drag.to >= 0 && drag.to != i) arrange(order.place(id, drag.to))
                            drag.finish()
                        }
                    ) { change, delta ->
                        change.consume()
                        drag.move(delta.y)
                    }
                }
                val style = Modifier.offset { IntOffset(0, drag.offset(i)) }
                    .then(if (selected) Modifier.background(Pantry.paper) else Modifier)
                PackRow(library.installed.getValue(id), i + 1, { details(id) },
                    { arrange(order.place(id, null)) }, style, handle)
            }
        }
    }
}
