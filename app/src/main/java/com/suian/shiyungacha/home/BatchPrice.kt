package com.suian.shiyungacha

/** 标签和缺价必须落在同一份上；补价时也要能找到非默认规格。 */
internal fun MealMenu.priceRows(tags: Set<String>, unpriced: Boolean): List<MenuDish> {
    if (tags.isEmpty() && !unpriced) return dishes
    return dishes.filter { dish ->
        optionsFor(dish).any { it.tags.containsAll(tags) && (!unpriced || it.priceFen == null) }
    }
}

/** 只交回改过的单品。空串是明确清空，格式有误则整批不写。 */
internal fun EditBasket.withBatchPrices(inputs: Map<String, String>): EditBasket? {
    if (inputs.isEmpty()) return this
    val prices = inputs.mapValues { (_, text) ->
        if (text.isBlank()) null else parseYuan(text) ?: return null
    }
    fun reprice(dish: MenuDish) =
        if (dish.id in prices) dish.copy(priceFen = prices[dish.id]) else dish

    // 已打开及暂存的表单也只改统一价，避免继续编辑时把旧价带回来。
    val next = menu.copy(dishes = menu.dishes.map(::reprice))
    return copy(menu = next, allowRepeat = false).mapStoredDishes(repriced = prices.keys, transform = ::reprice)
}
