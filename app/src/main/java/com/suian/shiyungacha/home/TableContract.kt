package com.suian.shiyungacha

import android.content.Context

/** 身份独立于显示名称。分类改名、切换同餐段菜单都不改变已经开出的食签。 */
internal data class MenuCategory(val id: String, val name: String)

internal data class MenuDish(
    val id: String,
    val name: String,
    val model: String? = null,
    val groups: Set<String> = emptySet(),
    val flavors: Set<String> = emptySet(),
    val methods: Set<String> = emptySet(),
    val ingredients: Set<String> = emptySet(),
    val photo: String? = null,
    // id 与菜单共同标识单品；foodId 只引用库餐品，不取代本地 ID 或菜名快照。
    val foodId: String? = LegacyFoods.foodId(model),
    // 有建议快照时，packName 为空表示使用个人菜名。建议基准和实际分类分开。
    val packName: String? = null,
    val packCategories: Set<String>? = null,
    // 最近可用的分享线索，缺包也不影响单品的身份、分类和抽取。
    val reference: MenuReference? = null,
) {
    val isHandwritten get() = foodId == null && model == null
}

/** 空 counts 表示从整套菜单任选一份；分类搭配只保存份数大于零的分类 ID。 */
internal data class Combination(
    val name: String = "",
    val counts: Map<String, Int> = emptyMap(),
)

internal data class MealMenu(
    val id: String,
    val meal: Meal,
    val name: String,
    val categories: List<MenuCategory>,
    val dishes: List<MenuDish> = emptyList(),
    val presets: List<Combination> = emptyList(),
    val selected: String? = null,
)

internal enum class RepeatRule { ASK, FILL, FREE, NEVER }

internal data class TableRules(
    val repeat: RepeatRule = RepeatRule.ASK,
    val recent: Boolean = false,
    val days: Int = 3,
    val reduction: Int = 50,
    val music: Boolean = true,
    val effects: Boolean = true,
)

/** 缺额由正式开席的匹配器给出；可同时看见每类都有菜、合在一起却不够的情况。 */
internal data class Shortage(
    val message: String,
    val mayRepeat: Boolean = false,
    val suggested: Map<String, Int>? = null,
)

/** 首页和菜单共用的草稿。文字输入和已勾选的菜分开，未提交的手写行不会进入抽取。 */
internal data class EditBasket(
    val menu: MealMenu,
    val plan: Combination,
    val allowRepeat: Boolean = false,
    val writing: String = "",
    val editingId: String? = null,
    val fields: Map<String, String> = emptyMap(),
)

/** 由首页完成跨页面动作。编辑器负责菜品、分栏、分类和受影响搭配的编辑。 */
internal class PickerActions(
    val change: (EditBasket) -> Unit,
    val back: () -> Unit,
    val cancel: () -> Unit,
    val select: (String) -> Unit,
    val create: () -> Unit,
    val delete: () -> Unit,
    val plan: () -> Unit,
    val save: (Boolean) -> Unit,
)

internal data class Adjustment(val menuId: String, val plan: Combination)

/** 家庭版开席服务。审片包保持独立入口，不依赖家庭数据。 */
internal interface DiningRoom {
    val catalog: List<Food>
    val packs: PackStore? get() = null
    fun openRecords()
    fun migrate(old: MenuBook, menus: List<MealMenu>, legacyCount: Int): List<MealMenu>
    fun shortage(menu: MealMenu, plan: Combination, rules: TableRules, allowRepeat: Boolean): Shortage?
    fun pending(menuId: String): List<String>
    fun discard(menuId: String): Boolean
    fun undoDiscard(menuId: String): Boolean
    fun serve(context: Context, menu: MealMenu, plan: Combination, rules: TableRules,
              quality: Quality, allowRepeat: Boolean): Boolean
    fun resume(context: Context, menu: MealMenu, rules: TableRules, quality: Quality): Boolean
    fun journal(context: Context)
    fun takeAdjustment(): Adjustment?
}
