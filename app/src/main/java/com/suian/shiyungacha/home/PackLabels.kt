package com.suian.shiyungacha

/** 原名供图鉴和菜单互传；分栏里的同名消歧和用户排序只作用在本地。 */
internal data class PackTagSnapshot(val id: String, val name: String, val facet: String, val facetName: String)

/** 每次切换资源包重建。整份 JSON 先决出赢家，再解析引用；不能因为某一行缺菜就借回下层文件。 */
internal class PackLabels(library: PackLibrary) {
    val facets: List<PackFacet>
    val options: Map<String, List<PackTagSnapshot>>
    private val byFood = mutableMapOf<String, MutableSet<PackTagSnapshot>>()
    private val pending = mutableMapOf<String, String>()
    private val counts = mutableMapOf<String, Int>()

    fun tagsFor(foodId: String?): List<PackTagSnapshot> = byFood[foodId].orEmpty().toList()

    /** 只给尚未选过的目录行填初值。个人删到空的标签也不应被重新补上。 */
    fun suggest(dish: MenuDish): MenuDish {
        val tags = byFood[dish.foodId] ?: return dish
        fun values(axis: PickerAxis) = tags.mapNotNullTo(linkedSetOf()) { tag ->
            if (tag.facet == axis.id) axis.legacy[tag.id] else null
        }
        return dish.copy(flavors = dish.flavors + values(PickerAxis.FLAVOR),
            methods = dish.methods + values(PickerAxis.METHOD),
            ingredients = dish.ingredients + values(PickerAxis.INGREDIENT))
    }

    fun waiting(path: String): String? = pending[path]?.let { "待补 ${counts[path]} 项 · $it" }

    private fun waitFor(path: String, reason: String) {
        pending.putIfAbsent(path, reason)
        counts[path] = (counts[path] ?: 0) + 1
    }

    init {
        val winners = buildMap {
            for (pack in library.layers) for ((path, file) in pack.labelFiles) {
                if (library.provider(path) === pack) put(path, file)
            }
        }
        val dimensions = winners.values.filterIsInstance<PackFacet>().associateBy { it.id }
        facets = dimensions.values.toList()
        val resolved = linkedMapOf<String, PackTagSnapshot>()
        fun labelPath(id: String) = "assets/" + id.replace(':', '/') + ".json"
        fun requires(from: PackManifest, to: PackManifest?): String? {
            if (to == null) return null
            val minimum = from.dependencies[to.id] ?: return null
            return if (PackSchema.meets(to.version, minimum)) null else "需要 ${to.id} $minimum 或更高版本"
        }

        for ((path, tag) in winners) {
            if (tag !is PackTag) continue
            val parent = dimensions[tag.facet]
            val owner = library.provider(path)!!.manifest
            val reason = if (parent == null) "缺少分栏 ${tag.facet}"
                else requires(owner, library.provider(labelPath(tag.facet))?.manifest)
            if (reason != null) waitFor(path, reason)
            else resolved[tag.id] = PackTagSnapshot(tag.id, tag.name, tag.facet, parent!!.name)
        }
        options = resolved.values.groupBy { it.facet }

        fun bind(path: String, from: PackManifest, tagId: String, foodId: String) {
            val tag = resolved[tagId]
            val tagPath = labelPath(tagId)
            val reason = when {
                tag == null -> pending[tagPath] ?: "缺少标签 $tagId"
                !library.defines(foodId) -> "缺少餐品 $foodId"
                else -> requires(from, library.provider(tagPath)?.manifest)
                    ?: requires(from, library.provider(labelPath(tag.facet))?.manifest)
                    ?: requires(from, library.source(foodId)?.manifest)
            }
            if (reason != null) waitFor(path, reason)
            else byFood.getOrPut(foodId) { linkedSetOf() }.add(tag!!)
        }
        for ((path, file) in winners) {
            if (file !is PackBindings) continue
            val from = library.provider(path)!!.manifest
            for ((tag, foods) in file.links) for (food in foods) bind(path, from, tag, food)
        }
        for (food in library.foods.values) {
            if (food.tags.isEmpty()) continue
            val from = library.source(food.id)!!.manifest
            for (tag in food.tags.distinct()) bind(food.directory + "food.json", from, tag, food.id)
        }
    }
}
