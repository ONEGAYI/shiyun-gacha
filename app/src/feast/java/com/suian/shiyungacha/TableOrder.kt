package com.suian.shiyungacha

import java.util.UUID

/** 一格的身份和显示快照。groupId 是搭配行 ID；整餐任选一份时为 null。 */
internal data class OrderSeat(
    val groupId: String?,
    val category: String,
    val dishId: String,
    val name: String,
    val model: String? = null,
    val photo: String? = null,
    val foodId: String? = LegacyFoods.foodId(model),
    // 只保存整餐要求共用的那组标签。以后改店、删菜，都不能改动已锁定的格。
    val sharedTags: Set<String> = emptySet(),
    val variantId: String? = null,
    val variantLabel: String? = null,
    val priceFen: Long? = null,
)

/** 菜单以后可以删空。原桌无需查菜单即可按原位呈现，只有再次抽取才查询当前菜单。 */
internal data class TableOrder(
    val menuId: String,
    val pool: String,
    val meal: Meal,
    val plan: Combination,
    val seats: List<OrderSeat>,
    val token: String = UUID.randomUUID().toString(),
) {
    // 只有旧桌未保存完整搭配，其 groupId 一定是分类 ID。
    constructor(menuId: String, pool: String, meal: Meal, preset: String, seats: List<OrderSeat>,
                token: String = UUID.randomUUID().toString()) : this(menuId, pool, meal,
        Combination(preset, seats.mapNotNull { it.groupId }.groupingBy { it }.eachCount()), seats, token)

    init { require(seats.isNotEmpty()) }
    val estimatedFen: Long? get() = seats.map { it.priceFen }.totalFen()

    // 同一菜单内只认单品 ID；一份签面可以借给多道菜，单品也可以换签面。
    private val dishIds = seats.mapTo(hashSetOf()) { it.dishId }
    operator fun contains(dish: MenuDish) = dish.id in dishIds
}
