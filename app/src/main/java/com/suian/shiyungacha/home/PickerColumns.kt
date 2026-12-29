package com.suian.shiyungacha

private val wordSeparator = Regex("""[\s\p{Z}]+""")

/** 只记录稳定 ID。缺包期间不删位置，补齐后仍回原处。 */
internal data class PickerLayout(val order: List<String> = emptyList(), val hidden: Set<String> = emptySet()) {
    fun move(id: String, step: Int, available: Set<String>): PickerLayout {
        val nearby = order.filter { it in available }
        val index = nearby.indexOf(id)
        if (index < 0) return this
        val other = nearby.getOrNull(index + step) ?: return this
        return copy(order = order.map { when (it) { id -> other; other -> id; else -> it } })
    }

    fun toggle(id: String) = copy(hidden = if (id in hidden) hidden - id else hidden + id)

    // 分栏 ID 不含换行或 !；一行一项，! 表示隐藏。只写本机偏好，不写菜单和导出包。
    fun encode() = order.joinToString("\n") { if (it in hidden) "!$it" else it }

    companion object {
        fun decode(text: String?): PickerLayout {
            val rows = text.orEmpty().lineSequence().filter { it.isNotEmpty() }.toList()
            return PickerLayout(rows.map { it.removePrefix("!") }.distinct(),
                rows.filter { it.startsWith("!") }.mapTo(mutableSetOf()) { it.drop(1) })
        }
    }
}

internal class PickerTab(
    override val id: String, val label: String, val choices: Map<String, String>,
    private val local: PickerAxis?, private val extra: Map<String, Set<String>>,
) : PickerField {
    override val sortKeys get() = choices.keys
    private val localIds = local?.legacy?.entries?.associate { it.value to it.key }.orEmpty()

    override fun values(dish: MenuDish): Set<String> {
        if (local == PickerAxis.GROUP) return local.values(dish)
        val linked = extra[dish.foodId].orEmpty()
        if (local == null) return linked.ifEmpty { setOf(UNTAGGED) }
        val tags = local.values(dish).mapNotNullTo(linkedSetOf()) { localIds[it] }
        return (tags + linked).ifEmpty { setOf(UNTAGGED) }
    }
}

/** 只给同名项加来源。两个作者都叫「粤菜」，文字相同也不能共用筛选键。 */
private fun distinguish(names: Map<String, String>): Map<String, String> {
    val counts = names.values.groupingBy { it }.eachCount()
    val qualified = names.mapValues { (id, name) ->
        if (counts[name] == 1) name
        else name + " · " + id.substringBefore(':', "本机")
    }
    val duplicates = qualified.values.groupingBy { it }.eachCount()
    return qualified.mapValues { (id, name) -> if (duplicates[name] == 1) name else "$name/${id.substringAfter('/')}" }
}

internal class PickerColumns(
    private val items: List<MenuDish>, categories: List<MenuCategory>, private val labels: PackLabels,
    prefs: PickerLayout = PickerLayout(), private val foods: Map<String, PackFood> = emptyMap(),
) {
    val all: Map<String, PickerTab>
    val visible: Map<String, PickerTab>
    val layout: PickerLayout
    val defaults: PickerLayout

    init {
        val local = PickerAxis.entries.associateBy { it.id }
        val titles = distinguish(local.mapValues { it.value.label } + labels.facets.associate { it.id to it.name })
        val extras = mutableMapOf<String, MutableMap<String, MutableSet<String>>>()
        for (item in items) {
            val id = item.foodId ?: continue
            for (tag in labels.tagsFor(id)) {
                // 固定标签已经作为可编辑初值进入单品。不能再用包里的值覆盖手动删改。
                if (tag.id in local[tag.facet]?.legacy.orEmpty()) continue
                extras.getOrPut(tag.facet) { mutableMapOf() }.getOrPut(id) { linkedSetOf() }.add(tag.id)
            }
        }
        defaults = PickerLayout(titles.keys.toList())
        layout = prefs.copy(order = (prefs.order + defaults.order).distinct())
        all = layout.order.filter { it in titles }.associateWith { id ->
            val axis = local[id]
            val choices = if (axis == PickerAxis.GROUP) axis.options(categories) else distinguish(
                axis?.legacy.orEmpty() + labels.options[id].orEmpty().associate { it.id to it.name } +
                    (UNTAGGED to UNTAGGED)
            )
            PickerTab(id, titles.getValue(id), choices, axis, extras[id].orEmpty())
        }
        visible = all.filterKeys { it !in layout.hidden }.ifEmpty {
            mapOf(PickerAxis.GROUP.id to all.getValue(PickerAxis.GROUP.id))
        }
    }

    /** 失效的是分栏、选项或最后一份引用时只去掉这一项，保留仍可用的交叉条件。 */
    fun valid(filters: Map<String, String>) = filters.filter { (id, tag) ->
        val tab = visible[id] ?: return@filter false
        tag in tab.choices && (id == PickerAxis.GROUP.id || items.any { tag in tab.values(it) })
    }

    fun active(id: String?) = visible[id] ?: visible.values.first()

    // 只在开始搜索时整理一次。字段间留空格，避免一个词跨过菜名和分类的边界。
    private val searchText by lazy {
        val builtIn = PickerAxis.entries.associate { it.id to all.getValue(it.id) }
        items.map { dish ->
            buildSet {
                add(dish.name)
                dish.foodId?.let { add(it) }
                foods[dish.foodId]?.let { food ->
                    add(food.name)
                    addAll(food.aliases)
                }
                // 导入菜单的原标签可能不在本机选项里，内置标签也可能有新的显示名。
                addAll(dish.flavors)
                addAll(dish.methods)
                addAll(dish.ingredients)
                for (tab in builtIn.values) {
                    tab.values(dish).mapNotNullTo(this) { if (it == UNTAGGED) null else tab.choices[it] }
                }
                // 只看这道菜绑定的扩展分栏，不让没有「菜系」标签的菜也命中「菜系」。
                for (tag in labels.tagsFor(dish.foodId)) {
                    if (tag.facet in builtIn) continue
                    val tab = all.getValue(tag.facet)
                    add(tab.label)
                    add(tab.choices.getValue(tag.id))
                }
            }.joinToString(" ").lowercase()
        }
    }

    private fun search(query: String): List<MenuDish> {
        if (query.isBlank()) return items
        val words = query.trim().lowercase().split(wordSeparator)
        return items.filterIndexed { index, _ -> words.all { it in searchText[index] } }
    }

    // 筛选是否有效只看完整货架，搜索暂时没有命中也要保留它。
    fun shelf(id: String, filters: Map<String, String>, query: String = "") =
        PickerShelf(search(query), active(id), valid(filters).mapKeys { visible.getValue(it.key) })
}
