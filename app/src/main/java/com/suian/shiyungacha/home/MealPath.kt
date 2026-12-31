package com.suian.shiyungacha

/** 搭配面板的来源决定完成和关闭时的去向。补菜时原面板退到编辑器后面。 */
internal data class Measure(
    val key: String,
    val amount: PortionEdit,
    val fromWall: Boolean,
)

internal data class MealPath(
    val lobby: FamilyLobby,
    val basket: EditBasket? = null,
    val panel: Measure? = null,
    val supplying: Boolean = false,
) {
    val menu get() = basket?.menu ?: lobby.active
    val lostGroups get() = panel?.amount?.let { amount ->
        amount.counts.keys - amount.parts.keys - menu?.categories.orEmpty().map { it.id }.toSet()
    }.orEmpty()

    fun edit(id: String? = null, create: Boolean = false): MealPath {
        val next = if (id == null) lobby else lobby.choose(id)
        return MealPath(next, next.begin(create, id))
    }

    /** 首次进菜单时尚未创建草稿，不能用编辑页持有的旧菜单盖掉已确认的更新。 */
    fun withBook(updated: FamilyLobby): MealPath {
        val tuning = panel?.let { current ->
            // 从待选餐回来时，同一菜单还可能存有另一次中断的搭配。
            val amount = updated.tuning[current.key]
            if (amount != null && current.amount == lobby.tuning[current.key]) current.copy(amount = amount)
            else current
        }
        val next = basket?.let { current ->
            val id = current.menu.id
            val saved = updated.menus.find { it.id == id }
            val synced = updated.drafts[id] ?: if (saved != null && current.menu == lobby.menus.find { it.id == id }) {
                current.copy(menu = saved)
            } else current.copy(menu = updated.bindLibrary(current.menu))
            // 补菜只借用菜单和未写完的输入。份数、条件和预算随本餐走，除非刚在草稿里迁移过分类。
            if (supplying && tuning != null && current.plan == panel?.amount?.combination)
                synced.copy(plan = tuning.amount.combination, allowRepeat = current.allowRepeat)
            else synced
        }
        return copy(lobby = updated, basket = next, panel = tuning)
    }

    fun change(value: EditBasket): MealPath {
        val previous = requireNotNull(basket).menu
        require(previous.id == value.menu.id)
        val next = if (previous.facets == value.menu.facets && previous.categories == value.menu.categories)
            lobby else lobby.includeTags(value.menu)
        val draft = if (next === lobby) value else value.copy(menu = next.bindLibrary(value.menu))
        return copy(lobby = next.edit(draft), basket = draft)
    }

    fun back() = copy(basket = null, supplying = false)
    fun cancel() = back().copy(lobby = lobby.cancel(requireNotNull(basket).menu.id))

    fun save(): MealPath {
        val draft = requireNotNull(basket)
        val next = lobby.save(draft.menu)
        if (!supplying) return MealPath(next.tune(draft.menu.id, null))
        val original = requireNotNull(panel).amount
        // 补菜时若删了分类，编辑器内明确选择的份数迁移也要带回。
        val adjusted = if (draft.plan == original.combination) original else PortionEdit.from(draft.plan)
        return back().copy(lobby = next).tune(adjusted)
    }

    fun previewImport(menu: MealMenu): MealMenu {
        val incoming = MenuImport(lobby, menu)
        incoming.menu.singleChoiceConflict()?.let { (dish, group) ->
            throw MenuFileError("「${dish.name}」在「${group.name}」里有多个标签，本机设为单选。" +
                "请到「管理标签」选中该组，在「组设置」改为多选后再导入（所有菜单共用），" +
                "或请分享者每道菜只保留一个标签再发。")
        }
        val imported = incoming.menu
        for (dish in imported.dishes) imported.variantError(dish)?.let {
            throw MenuFileError("「${dish.name}」的规格与本机标签不符：$it")
        }
        return availableName(incoming.preview)
    }

    /** 新建页还没改过就没有草稿，不把它显示的默认名算作占用。 */
    private fun availableName(menu: MealMenu): MealMenu {
        val taken = (lobby.menus.asSequence() + lobby.drafts.values.asSequence().map { it.menu })
            .filter { it.meal == menu.meal }.map { it.name }.toSet()
        if (menu.name !in taken) return menu
        var index = 2
        while (true) {
            val suffix = "（${index++}）"
            val base = menu.name.take(MENU_FILE_NAME_LIMIT - suffix.length).dropLastWhile { it.isHighSurrogate() }
            if (base + suffix !in taken) return menu.copy(name = base + suffix)
        }
    }

    /** 文件已经换了独立身份。预览过期或重复回调时，不能走 save 的覆盖分支。 */
    fun importCopy(menu: MealMenu): MealPath? {
        if (supplying || panel != null || menu.id in lobby.drafts ||
            lobby.menus.any { it.id == menu.id } || availableName(menu).name != menu.name) return null
        val incoming = MenuImport(lobby, menu)
        val copy = incoming.menu
        if (copy.singleChoiceConflict() != null || copy.dishes.any { copy.variantError(it) != null } ||
            copy.presets.any { !copy.supports(it) }) return null
        return MealPath(incoming.book.save(copy))
    }

    fun measure(wall: Combination? = null): MealPath {
        val target = requireNotNull(menu)
        val key = if (basket != null) FamilyLobby.editorKey(target.id) else target.id
        val initial = wall?.let { PortionEdit.from(it) } ?: lobby.tuning[key]
            ?: PortionEdit.from(basket?.plan ?: target.defaultCombination, basket?.allowRepeat ?: false)
        return copy(panel = Measure(key, initial, wall != null))
    }

    fun tune(amount: PortionEdit): MealPath {
        val current = requireNotNull(panel)
        return copy(lobby = lobby.tune(current.key, amount), panel = current.copy(amount = amount))
    }

    fun closePanel() = copy(lobby = lobby.tune(requireNotNull(panel).key, null), panel = null)

    fun toEditor(): MealPath {
        val amount = requireNotNull(panel).amount
        val draft = requireNotNull(basket)
        val selection = amount.combination
        val current = when {
            amount.single && selection == Combination() -> null
            draft.menu.presets.any { it == selection } -> selection.name
            else -> draft.menu.selected // 临时调整不重写常用
        }
        return closePanel().change(draft.copy(menu = draft.menu.copy(selected = current),
            plan = selection, allowRepeat = amount.allowRepeat))
    }

    fun supply(): MealPath {
        if (basket != null) return toEditor()
        val plan = requireNotNull(panel).amount
        val target = lobby.begin().copy(plan = plan.combination, allowRepeat = false)
        return copy(basket = target, supplying = true)
    }

    private fun replacePresets(next: MealMenu): MealPath {
        if (basket != null) return change(basket.copy(menu = next))
        // 只写预设，不覆盖用户在菜单页留存的菜品草稿。
        return copy(lobby = lobby.updatePresets(next))
    }

    fun keepPreset(): MealPath {
        val target = requireNotNull(menu)
        val portion = requireNotNull(panel).amount
        val name = portion.name.singleLineName().trim()
        if (!name.hasVisibleName() || portion.amount == 0 || !target.supports(portion.combination)) return this
        val named = portion.combination.copy(name = name)
        val saved = if (target.presets.any { it.name == name })
            target.presets.map { if (it.name == name) named else it } else target.presets + named
        return replacePresets(target.copy(presets = saved, selected = name)).tune(portion.copy(name = "", preset = name))
    }

    fun removePreset(name: String): MealPath {
        val target = requireNotNull(menu)
        val next = replacePresets(target.copy(presets = target.presets.filterNot { it.name == name },
            selected = target.selected.takeUnless { it == name }))
        val amount = requireNotNull(panel).amount
        return if (amount.preset == name) next.tune(amount.copy(preset = null)) else next
    }
}
