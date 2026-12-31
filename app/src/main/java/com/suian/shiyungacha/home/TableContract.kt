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
    // packCategories 已写入时，packName 为空表示使用个人菜名。
    val packName: String? = null,
    val packCategories: Set<String>? = null,
    // 最近可用的分享线索，缺包也不影响单品的身份、分类和抽取。
    val reference: MenuReference? = null,
    val tagIds: Set<String> = emptySet(),
    // null 是尚未建立基准的旧记录；仅借用外观的新菜显式保存空采纳记录。
    val adoption: DishAdoption? = null,
    val priceFen: Long? = null,
    val variants: List<DishVariant> = emptyList(),
    val defaultVariantId: String? = null,
) {
    val isHandwritten get() = foodId == null && model == null

    // v2 的空列表表示「已知没有建议」。缺包时先改名，用推荐集合不会包含的「未分类」
    // 标明只知道改名意图，等首次补包再建立基准；不把这次补齐报成分类变更。
    val categoryBaseline get() = packCategories?.takeUnless { it == NAME_ONLY }

    companion object {
        val NAME_ONLY = setOf(UNGROUPED)
    }
}

/** counts 的键是分类或条件行 ID。空表表示按整餐条件任选一份。 */
internal data class Combination(
    val name: String = "",
    val counts: Map<String, Int> = emptyMap(),
    val whole: TagRule = TagRule(),
    val parts: Map<String, TagRule> = emptyMap(),
    val sameFacet: String? = null,
    val budgetFen: Long? = null,
)

internal data class MealMenu(
    val id: String,
    val meal: Meal,
    val name: String,
    val categories: List<MenuCategory>,
    val dishes: List<MenuDish> = emptyList(),
    val presets: List<Combination> = emptyList(),
    val selected: String? = null,
    val facets: List<DishFacet> = emptyList(),
    // 本机完整投影允许为空；旧档及分享文件只提供用到的组，读取时仍需解释旧分栏。
    val explicitFacets: Boolean = false,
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
    val needsPricing: Boolean = false,
)

/** 首页和菜单共用的草稿。文字输入和已勾选的菜分开，未提交的菜品不会进入抽取。 */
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
