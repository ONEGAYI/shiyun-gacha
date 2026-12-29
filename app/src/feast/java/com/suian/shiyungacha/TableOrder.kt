package com.suian.shiyungacha

import java.util.UUID

/** 一格的身份和显示快照。groupId 为 null 表示从整池任选，category 仍保留实际菜类。 */
internal data class OrderSeat(
    val groupId: String?,
    val category: String,
    val dishId: String,
    val name: String,
    val model: String? = null,
    val photo: String? = null,
    val foodId: String? = LegacyFoods.foodId(model),
)

/** 菜单以后可以删空。原桌无需查菜单即可按原位呈现，只有再次抽取才查询当前菜单。 */
internal data class TableOrder(
    val menuId: String,
    val pool: String,
    val meal: Meal,
    val preset: String,
    val seats: List<OrderSeat>,
    val token: String = UUID.randomUUID().toString(),
) {
    init { require(seats.isNotEmpty()) }
    // 已经有引用的旧格在重新勾选后可能换了本地编号。无引用的格只认原编号，绝不查菜名。
    private val foodIds = seats.mapNotNullTo(hashSetOf()) { it.foodId }
    private val localIds = seats.mapNotNullTo(hashSetOf()) { if (it.foodId == null) it.dishId else null }
    operator fun contains(dish: MenuDish) = dish.id in localIds || dish.foodId in foodIds
    val plan get() = Combination(preset, seats.mapNotNull { it.groupId }.groupingBy { it }.eachCount())
}
