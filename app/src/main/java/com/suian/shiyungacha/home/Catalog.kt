package com.suian.shiyungacha

internal const val UNGROUPED = "未分类"
internal const val UNTAGGED = "未标注"

internal enum class PickerAxis(val label: String, private vararg val tags: String) {
    GROUP("类别"),
    FLAVOR("口味", "咸鲜", "香甜", "清淡", "辛辣", "浓香"),
    METHOD("做法", "蒸制", "水煮", "煎烙", "烘烤", "拌制", "油炸", "烧制"),
    INGREDIENT("食材", "面粉", "米谷", "蛋奶", "肉类", "水产", "豆类", "蔬果");

    val emptyTag get() = if (this == GROUP) UNGROUPED else UNTAGGED

    fun options(categories: List<MenuCategory>) =
        if (this == GROUP) categories.associate { it.id to it.name } + (UNGROUPED to UNGROUPED)
        else (tags.toList() + UNTAGGED).associateWith { it }

    fun values(dish: MenuDish) = when (this) {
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

/** 只按模型键取标签，名称始终来自运行中的菜品库。顺序也用于「全部菜品」首屏。 */
private val assortment = buildMap {
    fun tags(id: String, groups: String, flavors: String, methods: String, ingredients: String) {
        fun String.parts() = split(' ').toSet()
        put(id, MenuDish(id, "", id, groups.parts(), flavors.parts(), methods.parts(), ingredients.parts()))
    }
    tags("shaomai", "主食 点心", "咸鲜 浓香", "蒸制", "米谷 面粉")
    tags("har_gow", "点心", "清淡 咸鲜", "蒸制", "水产")
    tags("soy_milk", "饮品", "清淡", "水煮", "豆类")
    tags("tea_egg", "蛋品", "咸鲜", "水煮", "蛋奶")
    tags("lava_bun", "点心", "香甜", "蒸制", "面粉 蛋奶")
    tags("buns", "主食 点心", "咸鲜", "蒸制", "肉类 面粉")
    tags("huajuan", "主食 点心", "咸鲜", "蒸制", "面粉")
    tags("custard", "蛋品", "清淡 咸鲜", "蒸制", "蛋奶 肉类")
    tags("braise", "主食 主菜", "咸鲜 浓香", "烧制", "米谷 肉类")
    tags("wontons", "主食 粥汤", "咸鲜", "水煮", "面粉 肉类")
    tags("congee", "粥汤", "咸鲜", "水煮", "米谷 肉类 蛋奶")
    tags("soy_cruller", "主食", "浓香", "油炸", "面粉 豆类")
    tags("yogurt", "点心 饮品", "香甜", "拌制", "蛋奶 蔬果 米谷")
    tags("scallion_pie", "主食", "浓香 咸鲜", "煎烙", "面粉")
    tags("jianbing", "主食", "浓香", "煎烙", "面粉 蛋奶")
    tags("roujiamo", "主食", "浓香 咸鲜", "烘烤", "肉类 面粉")
    tags("hot_noodles", "主食", "浓香", "拌制", "面粉")
    tags("hulatang", "粥汤", "辛辣", "水煮", "面粉 蔬果")
    tags("rice_roll", "主食", "咸鲜", "蒸制", "米谷")
    tags("sandwich", "主食", "清淡", "烘烤", "蛋奶 面粉 蔬果")
    tags("corn_yam", "主食", "香甜 清淡", "蒸制", "米谷 蔬果")
}

internal fun catalogDish(food: Food, categories: List<MenuCategory>): MenuDish {
    val item = assortment[food.key] ?: return MenuDish(food.key, food.title, model = food.key)
    return item.copy(name = food.title, groups = item.groups.intersect(categories.map { it.id }.toSet()))
}

internal fun MealMenu.stock(
    catalog: List<Food>, loose: List<MenuDish> = emptyList(), library: PackLibrary = PackLibrary(),
): List<MenuDish> {
    // 库内按引用找回已选或暂时取消的原行，不能用目录键替换用户的单品 ID 和编辑内容。
    val remaining = (loose + dishes).associateByTo(linkedMapOf()) { it.id }
    val byFood = remaining.values.filter { it.foodId != null }.associateBy { it.foodId }
    val used = remaining.keys.toMutableSet()
    val models = catalog.associateBy { LegacyFoods.foodId(it.key) }
    val added = library.foods.values.map { food ->
        val original = byFood[food.id]
        if (original != null) remaining.remove(original.id)!!
        else {
            // 本地编号独立；手写菜、旧文件里的单品即使恰好占用了它也绝不能被认领。
            val model = models[food.id]?.key
            var local = model ?: ("p:" + food.id)
            while (!used.add(local)) local = "p:" + local
            val groups = categories.filter { it.id != UNGROUPED && it.name in food.categories }
            MenuDish(local, food.name, model, groups = groups.mapTo(linkedSetOf()) { it.id },
                foodId = food.id, packName = food.name, packCategories = food.recommended)
        }
    }
    val foods = catalog.associateBy { it.key }
    val shelf = (assortment.keys + foods.keys).mapNotNull { key ->
        val food = foods[key] ?: return@mapNotNull null
        val item = catalogDish(food, categories)
        if (item.foodId in library.foods) return@mapNotNull null
        remaining.remove(byFood[item.foodId]?.id ?: item.id) ?: item
    }
    return remaining.values.reversed() + added + shelf
}

/** 左栏计数只套用另外三轴，切到同轴另一个标签不会被前一次的选择锁死。 */
internal class PickerShelf(items: List<MenuDish>, axis: PickerAxis, filters: Map<PickerAxis, String>) {
    private val candidates = items.filter { dish ->
        filters.all { (other, tag) -> other == axis || tag in other.values(dish) }
    }
    private val counts = candidates.flatMap { axis.values(it) }.groupingBy { it }.eachCount()
    fun count(tag: String?) = if (tag == null) candidates.size else counts[tag] ?: 0

    val shown: List<MenuDish> = when {
        axis in filters -> candidates.filter { filters.getValue(axis) in axis.values(it) }
        axis == PickerAxis.GROUP -> candidates
        else -> {
            val order = axis.options(emptyList()).keys.toList()
            candidates.sortedBy { order.indexOf(axis.values(it).first()) }
        }
    }
}
