package com.suian.shiyungacha

/** 编辑时只替换这份草稿，最后按「保存奖池」才交回首页。 */
internal fun MenuBook.draft(index: Int): Pool =
    pools.getOrNull(index) ?: Pool(active.meal, active.meal.title, emptyList())

internal fun Pool.changeScene(scene: Meal, suggested: Boolean): Pool =
    copy(meal = scene, name = if (suggested) scene.title else name)

internal fun MenuBook.nameTaken(index: Int, name: String): Boolean =
    pools.indices.any { it != index && pools[it].name == name }

internal fun Pool.dishTaken(index: Int, name: String): Boolean =
    dishes.indices.any { it != index && dishes[it] == name }

internal fun Pool.editDish(index: Int, name: String?): Pool =
    copy(dishes = dishes.toMutableList().apply {
        when {
            name == null -> removeAt(index)
            index == size -> add(name)
            else -> set(index, name)
        }
    })

/** 菜品库只暂存本次新勾的菜名；取消时直接丢弃，不改外层草稿。 */
internal data class DishPicks(val pool: Pool, val names: List<String> = emptyList()) {
    fun toggle(title: String): DishPicks = when (title) {
        in pool.dishes -> this
        in names -> copy(names = names - title)
        else -> copy(names = names + title)
    }

    fun confirm() = pool.copy(dishes = pool.dishes + names)
}
