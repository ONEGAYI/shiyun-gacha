package com.suian.shiyungacha

internal const val UNGROUPED = "未分类"
internal const val UNTAGGED = "未标注"

internal interface PickerField {
    val id: String
    val sortKeys: Collection<String>
    fun values(dish: MenuDish): Set<String>
}

internal enum class PickerAxis(override val id: String, val label: String, vararg tags: Pair<String, String>) : PickerField {
    GROUP("menu.category", "类别"),
    FLAVOR("shiyun:facet/flavor", "口味", "savory" to "咸鲜", "sweet" to "香甜", "light" to "清淡",
        "spicy" to "辛辣", "rich" to "浓香", "sweet_sour" to "酸甜", "hot_sour" to "酸辣"),
    METHOD("shiyun:facet/method", "做法", "steamed" to "蒸制", "boiled" to "水煮", "pan_fried" to "煎烙",
        "baked" to "烘烤", "mixed" to "拌制", "fried" to "油炸", "braised" to "烧制", "brewed" to "冲调",
        "stir_fried" to "炒制", "stewed" to "炖煮", "cold" to "冷制"),
    INGREDIENT("shiyun:facet/ingredient", "食材", "wheat" to "面粉", "grains" to "米谷", "egg_milk" to "蛋奶",
        "meat" to "肉类", "seafood" to "水产", "beans" to "豆类", "produce" to "蔬果", "sugar" to "糖");

    // 菜单旧字段保存固定中文值。只用完整轴和标签 ID 对接，不拿显示名反查。
    val legacy = tags.associate { (key, value) -> "shiyun:tag/$key" to value }
    override val sortKeys get() = options(emptyList()).keys

    val emptyTag get() = if (this == GROUP) UNGROUPED else UNTAGGED

    fun options(categories: List<MenuCategory>) =
        if (this == GROUP) categories.associate { it.id to it.name } + (UNGROUPED to UNGROUPED)
        else (legacy.values + UNTAGGED).associateWith { it }

    override fun values(dish: MenuDish) = when (this) {
        GROUP -> dish.groups
        FLAVOR -> dish.flavors
        METHOD -> dish.methods
        INGREDIENT -> dish.ingredients
    }.ifEmpty { setOf(emptyTag) }

    fun toggle(dish: MenuDish, tag: String): MenuDish {
        val before = values(dish) - emptyTag
        val after = when (tag) {
            emptyTag -> emptySet()
            in before -> before - tag
            else -> before + tag
        }
        return when (this) {
            GROUP -> dish.copy(groups = after)
            FLAVOR -> dish.copy(flavors = after)
            METHOD -> dish.copy(methods = after)
            INGREDIENT -> dish.copy(ingredients = after)
        }
    }
}

/** 还没有菜单标签快照时，以内置分栏和已启用包构成目录。已有快照时不重新补回已删的标签。 */
internal fun PackLabels.pickerFacets(categories: List<MenuCategory>): List<DishFacet> {
    val axes = PickerAxis.entries.associateBy { it.id }
    val names = axes.mapValues { it.value.label } + facets.associate { it.id to it.name }
    return names.map { (id, name) ->
        val axis = axes[id]
        val tags = if (axis == PickerAxis.GROUP) axis.options(categories) else buildMap {
            // 旧菜单以固定中文值保存标签。包可以增加选项，不能替已有个人菜改名。
            putAll(axis?.legacy.orEmpty())
            for (tag in options[id].orEmpty()) putIfAbsent(tag.id, tag.name)
        }
        DishFacet(id, name, tags)
    }
}

/** 只有本次新生成的库候选可按包的别名和餐品 ID 搜索，不能凭外观或是否勾选推断。 */
private class PickerStock(private val rows: List<MenuDish>, val freshIds: Set<String>) : AbstractList<MenuDish>() {
    override val size get() = rows.size
    override fun get(index: Int) = rows[index]
}

internal val List<MenuDish>.freshPickerIds get() = (this as? PickerStock)?.freshIds.orEmpty()

/** 每个单品只占一行。只有同名同外观的行能占用库的快捷位置，改名、借外观的菜仍可并存。 */
internal fun MealMenu.stock(loose: List<MenuDish> = emptyList(), library: PackLibrary): List<MenuDish> {
    val remaining = (loose + dishes).associateByTo(linkedMapOf()) { it.id }
    val slots = remaining.values.filter { it.name == library.foods[it.foodId]?.name }.associateBy { it.foodId }
    val used = remaining.keys.toMutableSet()
    val fresh = mutableSetOf<String>()
    val catalog = if (!explicitFacets && facets.isEmpty()) copy(facets = library.labels.pickerFacets(categories)) else this
    val categoryNames = categories.mapTo(mutableSetOf()) { it.name }
    val candidates = library.foods.values.map { food ->
        val original = slots[food.id]
        if (original != null) return@map remaining.remove(original.id)!!
        var local = LegacyFoods.defaultLocalId(food.id)
        while (!used.add(local)) local = "p:" + local
        fresh.add(local)
        val preset = library.presetValues(food.id)
        val dish = MenuDish(local, food.name, foodId = food.id, packName = food.name, packCategories = food.recommended,
            adoption = DishAdoption(food.id, preset))
        // 先检查整组建议，再预览已有类别：不能因为缺一类就替用户做单选，也不能在浏览时新建类别。
        val group = PickerAxis.GROUP.id
        val preview = if (catalog.presetBlock(group, food.recommended) == null)
            preset + (group to food.recommended.filterTo(linkedSetOf()) { catalog.presetCategory(it) in categoryNames })
        else preset - group
        catalog.applyPresetFields(dish, preview, preview.keys).second
    }
    return PickerStock(remaining.values.reversed() + candidates, fresh)
}

/** 左栏计数只套用其他轴，切到同轴另一个标签不会被前一次的选择锁死。 */
internal class PickerShelf(items: List<MenuDish>, axis: PickerField, filters: Map<out PickerField, String>) {
    private val selected = filters[axis]
    private val candidates = items.filter { dish ->
        filters.all { (other, tag) -> other == axis || tag in other.values(dish) }
    }
    private val counts = candidates.asSequence().flatMap { axis.values(it) }.groupingBy { it }.eachCount()
    fun count(tag: String?) = if (tag == null) candidates.size else counts[tag] ?: 0

    val shown: List<MenuDish> = when {
        selected != null -> candidates.filter { selected in axis.values(it) }
        axis.id == PickerAxis.GROUP.id -> candidates
        else -> {
            val order = axis.sortKeys.withIndex().associate { it.value to it.index }
            candidates.sortedBy { order[axis.values(it).first()] ?: -1 }
        }
    }
}
