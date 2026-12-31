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

internal class PickerTab(private val facet: DishFacet, val label: String) : PickerField {
    override val id = facet.id
    private val local = PickerAxis.entries.find { it.id == id }
    val choices = if (local == PickerAxis.GROUP) facet.tags else distinguish(facet.tags + (UNTAGGED to UNTAGGED))
    override val sortKeys get() = choices.keys
    private val localIds = local?.legacy?.entries?.associate { it.value to it.key }.orEmpty()

    override fun values(dish: MenuDish): Set<String> {
        if (local == PickerAxis.GROUP) {
            return dish.groups.filterTo(linkedSetOf()) { it in facet.tags }.ifEmpty { setOf(UNGROUPED) }
        }
        val tags = linkedSetOf<String>()
        local?.values(dish)?.mapNotNullTo(tags) { localIds[it]?.takeIf(facet.tags::containsKey) }
        dish.tagIds.filterTo(tags) { it in facet.tags }
        return tags.ifEmpty { setOf(UNTAGGED) }
    }

    fun addSearchTerms(dish: MenuDish, terms: MutableSet<String>) {
        // 同名消歧附带的来源和编号不是用户的标签，不放进搜索文本。
        values(dish).mapNotNullTo(terms) { facet.tags[it] }
        if (local != null && local != PickerAxis.GROUP) {
            // 旧菜单可能有不在内置字典里的原文；已知 ID 则只搜当前名称。
            local.values(dish).filterTo(terms) { it != UNTAGGED && it !in localIds }
        }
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
    facets: List<DishFacet>? = null,
) {
    val all: Map<String, PickerTab>
    val visible: Map<String, PickerTab>
    val layout: PickerLayout
    val defaults: PickerLayout
    private val fresh = items.freshPickerIds
    private val unfiltered = PickerTab(DishFacet("", "全部"), "全部")

    init {
        val enabled = (facets ?: labels.pickerFacets(categories)).filter { it.enabled }.associateBy { it.id }
        val titles = distinguish(enabled.mapValues { it.value.name })
        defaults = PickerLayout(titles.keys.toList())
        layout = prefs.copy(order = (prefs.order + defaults.order).distinct())
        all = layout.order.filter { it in titles }.associateWith { id ->
            PickerTab(enabled.getValue(id), titles.getValue(id))
        }
        visible = all.filterKeys { it !in layout.hidden }.ifEmpty {
            // 本机偏好可能隐藏了菜单仅剩的分栏。若菜单全部禁用，仍然能按菜名选菜。
            all.values.take(1).associateBy { it.id }
        }
    }

    /** 失效的是分栏、选项或最后一份引用时只去掉这一项，保留仍可用的交叉条件。 */
    fun valid(filters: Map<String, String>) = filters.filter { (id, tag) ->
        val tab = visible[id] ?: return@filter false
        tag in tab.choices && (id == PickerAxis.GROUP.id || items.any { tag in tab.values(it) })
    }

    fun active(id: String?) = visible[id] ?: visible.values.firstOrNull() ?: unfiltered

    fun isCandidate(dish: MenuDish) = dish.id in fresh

    // 只在开始搜索时整理一次。字段间留空格，避免一个词跨过菜名和分类的边界。
    private val searchText by lazy {
        items.map { dish ->
            buildSet {
                add(dish.name)
                for (tab in all.values) tab.addSearchTerms(dish, this)
                if (isCandidate(dish)) {
                    // 菜单可停用分栏，但未选的库候选仍能按资源包原文查到。
                    dish.foodId?.let { add(it) }
                    foods[dish.foodId]?.let { food ->
                        addAll(food.aliases)
                        addAll(food.categories)
                    }
                    for (tag in labels.tagsFor(dish.foodId)) {
                        add(tag.facetName)
                        add(tag.name)
                    }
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
