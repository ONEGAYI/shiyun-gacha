package com.suian.shiyungacha

import java.util.UUID

internal fun DishInput.priceText(variantId: String? = null): String =
    priceTexts[variantId.orEmpty()] ?: fenInput(
        if (variantId == null) dish.priceFen else dish.variants.find { it.id == variantId }?.priceFen
    )

internal fun DishInput.invalidPrice(variantId: String? = null): Boolean {
    val text = priceTexts[variantId.orEmpty()] ?: return false
    return text.isNotBlank() && parseYuan(text) == null
}

internal fun DishInput.formError(menu: MealMenu): String? {
    if (invalidPrice()) return "统一价无效或过大，请填非负金额，最多两位小数"
    val index = dish.variants.indexOfFirst { invalidPrice(it.id) }
    if (index >= 0) return "规格 ${index + 1} 的价格无效或过大，请填非负金额，最多两位小数"
    return menu.variantError(dish)
}

/** 分值随输入同步。比如「3.」不能当作未标价，「3.0」也不应在打字时跳成「3」。 */
internal fun EditBasket.typeDishPrice(text: String, variantId: String? = null): EditBasket {
    val input = dishInput()
    val dish = input.dish
    val price = parseYuan(text)
    val changed = if (variantId == null) dish.copy(priceFen = price) else {
        if (dish.variants.none { it.id == variantId }) return this
        dish.copy(variants = dish.variants.map { if (it.id == variantId) it.copy(priceFen = price) else it })
    }
    val key = variantId.orEmpty()
    val prices = if (text.isBlank() || text == fenInput(price)) input.priceTexts - key
        else input.priceTexts + (key to text)
    return storeInput(input.copy(dish = changed, priceTexts = prices))
}

internal fun EditBasket.addVariant(): EditBasket {
    val input = dishInput()
    val row = DishVariant(UUID.randomUUID().toString(), emptySet())
    return storeInput(input.copy(dish = input.dish.copy(variants = input.dish.variants + row)))
}

internal fun EditBasket.removeVariant(id: String): EditBasket {
    val input = dishInput()
    val dish = input.dish
    val changed = dish.copy(variants = dish.variants.filterNot { it.id == id },
        defaultVariantId = dish.defaultVariantId?.takeUnless { it == id })
    return storeInput(input.copy(dish = changed, priceTexts = input.priceTexts - id))
}

internal fun EditBasket.toggleDefaultVariant(id: String): EditBasket {
    val input = dishInput()
    if (input.dish.variants.none { it.id == id }) return this
    val star = id.takeUnless { it == input.dish.defaultVariantId }
    return storeInput(input.copy(dish = input.dish.copy(defaultVariantId = star)))
}

private fun EditBasket.editVariant(
    id: String, target: MealMenu = menu, edit: (DishVariant) -> DishVariant,
): EditBasket {
    val input = dishInput()
    if (input.dish.variants.none { it.id == id }) return this
    val rows = input.dish.variants.map { if (it.id == id) edit(it) else it }
    return copy(menu = target).storeInput(input.copy(dish = input.dish.copy(variants = rows)))
}

/** 单选只替换本行所选。与公共标签冲突时提示修改，不擅自改整道菜或其他行。 */
internal fun EditBasket.toggleVariantTag(id: String, groupId: String, tag: String): EditBasket {
    if (tag == UNGROUPED) return this
    val group = menu.editorGroups().find { it.id == groupId && it.enabled && tag in it.tags } ?: return this
    val next = if (groupId == PickerAxis.GROUP.id) menu.includingCategory(tag, group.tags.getValue(tag)) else menu
    return editVariant(id, next) { row ->
        val tags = when {
            tag in row.tagIds -> row.tagIds - tag
            group.single -> (row.tagIds - group.tags.keys) + tag
            else -> row.tagIds + tag
        }
        row.copy(tagIds = tags)
    }
}

internal fun EditBasket.setVariantAppearance(id: String, look: VariantAppearance?) =
    editVariant(id) { it.copy(appearance = look) }

internal fun EditBasket.useVariantModel(id: String, foodId: String, library: PackLibrary): EditBasket {
    if (!library.defines(foodId)) return this
    val look = VariantAppearance(foodId, reference = library.currentReference(foodId, writing.trim()))
    return setVariantAppearance(id, look)
}
