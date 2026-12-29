package com.suian.shiyungacha

import org.json.JSONArray
import org.json.JSONObject
import java.util.UUID

private const val LOOSE = "pantry.loose."
private const val INPUT = "pantry.input"
private const val UNFINISHED = "pantry.unfinished"

// 取消勾选仍留在本次可挑的菜里，保存菜单时只取 menu.dishes。身份、改过的类别和照片都保留。
private fun MenuDish.pack() = JSONObject().apply {
    put("name", name)
    put("model", model)
    put("foodId", foodId)
    put("packName", packName)
    packCategories?.let { put("packCategories", JSONArray(it)) }
    put("photo", photo)
    put("reference", reference?.json())
    put("groups", JSONArray(groups))
    put("flavors", JSONArray(flavors))
    put("methods", JSONArray(methods))
    put("ingredients", JSONArray(ingredients))
}.toString()

private fun unpack(id: String, data: String): MenuDish {
    val row = JSONObject(data)
    fun tags(key: String): Set<String> {
        val values = row.getJSONArray(key)
        return (0 until values.length()).mapTo(linkedSetOf()) { values.getString(it) }
    }
    val model = row.optString("model").ifEmpty { null }
    return MenuDish(id, row.getString("name"), model,
        tags("groups"), tags("flavors"), tags("methods"), tags("ingredients"),
        row.optString("photo").ifEmpty { null }, row.optString("foodId").ifEmpty { LegacyFoods.foodId(model) },
        row.optString("packName").ifEmpty { null }, if (row.has("packCategories")) tags("packCategories") else null,
        reference = row.optJSONObject("reference")?.let(MenuReference::read))
}

internal fun EditBasket.looseDishes() = fields.filterKeys { it.startsWith(LOOSE) }
    .map { (key, value) -> unpack(key.removePrefix(LOOSE), value) }

/** 先对照编辑时的行判断有没有改名，不能等补包后再拿新库名猜。 */
private fun MenuDish.withInput(input: MenuDish, title: String): MenuDish {
    val follow = input.packName?.takeIf { it == title }
    val editedName = foodId != null && (title != name || follow != null)
    // 留在输入框期间可能已经补包；来源和分类基准以菜单中最新一行为准。
    return input.copy(name = title, packName = follow, reference = reference,
        packCategories = packCategories ?: MenuDish.NAME_ONLY.takeIf { editedName })
}

/** 未勾选的行和只改了标签的输入也跟随库名；保留正在输入的个人名。 */
internal fun EditBasket.followPacks(library: PackLibrary): EditBasket {
    val updated = fields.mapValues { (key, value) ->
        if (key.startsWith(LOOSE)) {
            val dish = unpack(key.removePrefix(LOOSE), value)
            val next = dish.followPacks(library)
            if (next != dish) next.pack() else value
        } else value
    }
    val next = copy(menu = menu.followPacks(library), fields = updated)
    if (editingId == null || INPUT !in fields) return next
    val before = menu.dishes.find { it.id == editingId && it.foodId in library.foods } ?: return next
    return next.writeDish(before.withInput(inputDish(), writing).followPacks(library))
}

internal fun EditBasket.toggleDish(dish: MenuDish): EditBasket {
    val old = menu.dishes.find { it.id == dish.id }
    val key = LOOSE + dish.id
    val updated = if (old == null) copy(menu = menu.copy(dishes = menu.dishes + dish), fields = fields - key)
        else copy(menu = menu.copy(dishes = menu.dishes - old), fields = fields + (key to old.pack()))
    return if (editingId == dish.id) updated.clearInput().copy(allowRepeat = false)
        else updated.copy(allowRepeat = false)
}

internal fun EditBasket.inputDish(): MenuDish =
    fields[INPUT]?.let { unpack(editingId.orEmpty(), it).copy(name = writing) } ?: MenuDish("", writing)

internal val EditBasket.hasInput get() = writing.isNotEmpty() || editingId != null || INPUT in fields

internal fun EditBasket.writeDish(dish: MenuDish): EditBasket {
    // 手写到一半收起面板，又从已选清单改另一道菜时，单独留住那一行。
    val keep = if (editingId == null && hasInput && dish.id.isNotEmpty())
        fields + (UNFINISHED to inputDish().pack()) else fields
    return copy(editingId = dish.id.ifEmpty { null }, writing = dish.name,
        fields = keep + (INPUT to dish.copy(name = "").pack()))
}

internal fun EditBasket.clearInput(): EditBasket {
    val cleared = copy(editingId = null, writing = "", fields = fields - INPUT - UNFINISHED)
    return fields[UNFINISHED]?.let { cleared.writeDish(unpack("", it)) } ?: cleared
}

internal fun EditBasket.acceptDish(): EditBasket? {
    val input = inputDish()
    val name = input.name.singleLineName().trim()
    if (!name.hasVisibleName()) return null
    val dishes = if (editingId == null) {
        menu.dishes + input.copy(id = UUID.randomUUID().toString(), name = name)
    } else {
        if (menu.dishes.none { it.id == editingId }) return null
        menu.dishes.map {
            if (it.id == editingId) it.withInput(input, name) else it
        }
    }
    return clearInput().copy(menu = menu.copy(dishes = dishes), allowRepeat = false)
}

internal const val CURRENT_PLAN = -1

internal fun EditBasket.references(id: String) = buildMap {
    if (id in plan.counts) put(CURRENT_PLAN, plan)
    menu.presets.forEachIndexed { index, preset ->
        if (id in preset.counts) put(index, preset)
    }
}

/** choices 缺行是尚未决定；显式 null 才是移除。修正全部引用后一次交回草稿。 */
internal fun EditBasket.removeCategory(id: String, choices: Map<Int, String?>): EditBasket? {
    if (id == UNGROUPED || menu.categories.none { it.id == id }) return null
    val remaining = menu.categories.filterNot { it.id == id }
    if (references(id).keys.any { index ->
        index !in choices || choices[index]?.let { dest -> remaining.none { it.id == dest } } == true
    }) return null
    fun adjust(index: Int, before: Combination): Combination {
        val n = before.counts[id] ?: return before
        val counts = before.counts.toMutableMap()
        counts.remove(id)
        choices[index]?.let { dest -> counts[dest] = counts.getOrDefault(dest, 0) + n }
        return before.copy(counts = counts)
    }
    val presets = menu.presets.mapIndexedNotNull { index, preset ->
        adjust(index, preset).takeUnless { id in preset.counts && it.counts.isEmpty() }
    }
    val current = adjust(CURRENT_PLAN, plan)
    val adjusted = if (current in presets) current else current.copy(name = "")
    val selected = menu.selected?.takeIf { name -> presets.any { it.name == name } }
    fun strip(dish: MenuDish) = dish.copy(groups = dish.groups - id)
    val next = menu.copy(categories = remaining, dishes = menu.dishes.map(::strip),
        presets = presets, selected = selected)
    val cleaned = fields.mapValues { (key, data) ->
        if (key == INPUT || key == UNFINISHED || key.startsWith(LOOSE)) strip(unpack("", data)).pack() else data
    }
    return copy(menu = next, plan = adjusted, fields = cleaned, allowRepeat = false)
}

internal fun MealMenu.renameMenu(value: String, menus: List<MealMenu>): MealMenu? {
    val next = value.singleLineName().trim()
    if (!next.hasVisibleName()) return null
    // 旧版可能已有两套同名菜单，没改名时仍可编辑和保存。
    if (next != name && menus.any { it.id != id && it.meal == meal && it.name == next }) return null
    return copy(name = next)
}

internal fun MealMenu.category(id: String?, value: String): MealMenu? {
    val next = value.singleLineName().trim()
    if (id == UNGROUPED || next == UNGROUPED || !next.hasVisibleName()) return null
    if (categories.any { it.id != id && it.name == next }) return null
    if (id != null) {
        if (categories.none { it.id == id }) return null
        return copy(categories = categories.map { if (it.id == id) it.copy(name = next) else it })
    }
    val custom = MenuCategory(UUID.randomUUID().toString(), next)
    return copy(categories = categories.filterNot { it.id == UNGROUPED } + custom + MenuCategory(UNGROUPED, UNGROUPED))
}
