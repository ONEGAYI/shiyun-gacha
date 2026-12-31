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
        "stir_fried" to "炒制", "stewed" to "炖煮"),
    INGREDIENT("shiyun:facet/ingredient", "食材", "wheat" to "面粉", "grains" to "米谷", "egg_milk" to "蛋奶",
        "meat" to "肉类", "seafood" to "水产", "beans" to "豆类", "produce" to "蔬果");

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

/** 菜品库只认启用的定义。已选或刚取消的菜保留原编号，缺包时也可继续编辑。 */
internal fun MealMenu.stock(loose: List<MenuDish> = emptyList(), library: PackLibrary): List<MenuDish> {
    val remaining = (loose + dishes).associateByTo(linkedMapOf()) { it.id }
    val byFood = remaining.values.filter { it.foodId != null }.associateBy { it.foodId }
    val used = remaining.keys.toMutableSet()
    val candidates = library.foods.values.map { food ->
        val original = byFood[food.id]
        if (original != null) return@map remaining.remove(original.id)!!
        var local = LegacyFoods.defaultLocalId(food.id)
        while (!used.add(local)) local = "p:" + local
        val groups = categories.filter { it.id != UNGROUPED && it.name in food.categories }
        library.labels.suggest(MenuDish(local, food.name, groups = groups.mapTo(linkedSetOf()) { it.id },
            foodId = food.id, packName = food.name, packCategories = food.recommended))
    }
    return remaining.values.reversed() + candidates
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
