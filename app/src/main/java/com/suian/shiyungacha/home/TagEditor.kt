package com.suian.shiyungacha

import java.text.Normalizer
import java.util.UUID

internal fun tagName(input: String, used: Collection<String>): String? {
    val name = input.singleLineName().trim()
    if (!name.hasVisibleName() || name.length > 128 || name == UNGROUPED || name == UNTAGGED ||
        !Charsets.UTF_8.newEncoder().canEncode(name) || '\uFFFE' in name || '\uFFFF' in name) return null
    fun key(text: String) = Normalizer.normalize(text, Normalizer.Form.NFKC).lowercase()
    val want = key(name)
    return name.takeUnless { used.any { key(it) == want } }
}

internal fun List<DishFacet>.newTagGroup(value: String): DishFacet? {
    val name = tagName(value, map { it.name }) ?: return null
    return DishFacet(UUID.randomUUID().toString(), name)
}

internal fun DishFacet.newTag(value: String): Pair<String, String>? {
    val name = tagName(value, tags.values) ?: return null
    return UUID.randomUUID().toString() to name
}

/** tagFacets 只显示本菜单已有类别；展开后还能从共享库挑选其他类别，复用原 ID。 */
internal fun MealMenu.editorGroups(): List<DishFacet> {
    val shared = facets.find { it.id == PickerAxis.GROUP.id }?.tags.orEmpty()
    return tagFacets().map { if (it.id == PickerAxis.GROUP.id) it.copy(tags = shared + it.tags) else it }
}

internal fun MealMenu.includingCategory(id: String, name: String): MealMenu {
    if (categories.any { it.id == id }) return this
    val updated = categories.filterNot { it.id == UNGROUPED } + MenuCategory(id, name) + MenuCategory(UNGROUPED, UNGROUPED)
    return copy(categories = updated)
}

internal fun EditBasket.addDishGroup(value: String): EditBasket? {
    val groups = menu.editorGroups()
    val created = groups.newTagGroup(value) ?: return null
    return copy(menu = menu.copy(facets = groups + created))
}

internal fun EditBasket.enableDishGroup(id: String): EditBasket = copy(menu = menu.copy(
    facets = menu.editorGroups().map { if (it.id == id) it.copy(enabled = true) else it }
))

internal fun EditBasket.addDishTag(
    groupId: String, value: String, onProblem: (String) -> Unit = {},
): EditBasket? {
    val groups = menu.editorGroups()
    val group = groups.find { it.id == groupId && it.enabled } ?: return null
    val tag = group.newTag(value) ?: return null
    val updated = groups.map { if (it.id == groupId) it.copy(tags = it.tags + tag) else it }
    return copy(menu = menu.copy(facets = updated)).editDishTag(groupId, tag.first, onProblem)
}

/** 批量操作先整批检查，内联操作在这里检查。主动清空也是个人选择，保留原预设和比较基准。 */
internal fun MealMenu.setDishTag(
    dish: MenuDish, group: DishFacet, tag: String, add: Boolean, onProblem: (String) -> Unit = {},
): MenuDish {
    if (group.single && add && tag != UNGROUPED) {
        group.singleVariantProblem(dish, tag)?.let { onProblem(it); return dish }
    }
    val before = tagsOf(dish)
    val after = when {
        !add -> before - tag
        tag == UNGROUPED -> before - group.tags.keys
        group.single -> (before - group.tags.keys) + tag
        group.id == PickerAxis.GROUP.id -> (before - UNGROUPED) + tag
        else -> before + tag
    }
    return withTags(dish, after).personalTag(group.id)
}

internal fun MenuDish.personalTag(groupId: String): MenuDish {
    val original = adoption ?: DishAdoption(source = foodId)
    return copy(adoption = original.copy(personal = original.personal + groupId))
}

internal fun EditBasket.toggleDishTag(groupId: String, tag: String, onProblem: (String) -> Unit = {}) =
    editDishTag(groupId, tag, onProblem) ?: this

private fun EditBasket.editDishTag(groupId: String, tag: String, onProblem: (String) -> Unit): EditBasket? {
    val group = menu.editorGroups().find { it.id == groupId && it.enabled && tag in it.tags } ?: return null
    val dish = inputDish()
    val add = tag !in menu.tagsOf(dish)
    val next = if (groupId == PickerAxis.GROUP.id && tag != UNGROUPED)
        menu.includingCategory(tag, group.tags.getValue(tag)) else menu
    val changed = next.setDishTag(dish, group, tag, add, onProblem)
    return if (changed === dish) null else copy(menu = next).writeDish(changed)
}
