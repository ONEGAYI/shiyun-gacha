package com.suian.shiyungacha

import org.junit.Assert.*
import org.junit.Test

class MealPathTest {
    private val cup = MenuDish("a", "酸奶", groups = setOf("饮品"))
    private val more = Combination("赶车", mapOf("主食" to 2, "饮品" to 1))
    private val menu = MealMenu("m", Meal.BREAKFAST, "东巷", categoriesFor(Meal.BREAKFAST),
        listOf(cup), listOf(more), more.name)
    private val home = MealPath(FamilyLobby().save(menu))
    private val two = PortionEdit(false, mapOf("饮品" to 2))

    @Test fun menuMeasurementsReturnToTheEditorAndBackNeverCommits() {
        val start = home.edit().change(EditBasket(menu.copy(name = "南门"), more, writing = "手打"))
        val panel = start.measure().tune(two)
        assertEquals(start, panel.closePanel())
        val applied = panel.toEditor()
        assertEquals(two.combination, applied.basket!!.plan)
        assertEquals("手打", applied.basket!!.writing)
        assertNull(applied.panel)
        assertEquals(menu, applied.back().lobby.active)
        assertEquals(two.combination, applied.back().edit().basket!!.plan)
        assertEquals(home, applied.cancel())
        assertEquals("南门", applied.save().lobby.active!!.name)
        assertEquals(more, applied.save().lobby.active!!.defaultCombination)
    }

    @Test fun shortageSupplyReturnsToTheSameCountsWithoutDrawingOrApplyingAHiddenEdit() {
        val panel = home.measure().tune(two)
        val add = panel.supply()
        assertTrue(add.supplying)
        assertEquals(panel, add.back())
        val draft = add.basket!!.copy(menu = menu.copy(dishes = menu.dishes + cup.copy(id = "b", name = "牛奶")))
        val left = add.change(draft).back()
        assertEquals(two, left.panel!!.amount)
        assertEquals(1, left.lobby.active!!.dishes.size)
        assertEquals(2, left.supply().basket!!.menu.dishes.size)
        val saved = left.supply().save()
        assertEquals(two, saved.panel!!.amount)
        assertEquals(2, saved.lobby.active!!.dishes.size)
        assertNull(saved.basket)
        assertFalse(saved.supplying)
        assertEquals(more, saved.closePanel().lobby.active!!.defaultCombination)
        assertEquals(panel, add.change(draft).cancel())
    }

    @Test fun editingAndAddingFromTheSameEditorNeverCreatesANestedSecondMenu() {
        val changed = home.edit().measure().tune(two).supply()
        assertNull(changed.panel)
        assertFalse(changed.supplying)
        assertEquals(two.combination, changed.basket!!.plan)
        assertEquals(1, changed.lobby.drafts.size)
        assertEquals(home, changed.cancel())
    }

    @Test fun interruptedCountsHaveSeparateKeysAndExplicitCancelClearsOnlyTheCurrentOne() {
        val editing = home.edit().measure().tune(two)
        val restart = MealPath(MenuCodec.decode(MenuCodec.encode(editing.lobby)))
        val another = restart.measure().tune(two.adjust("饮品", 4))
        val again = MealPath(another.lobby)
        assertEquals(4, again.measure().panel!!.amount.amount)
        assertEquals(two, again.edit().measure().panel!!.amount)
        assertEquals(4, again.edit().measure().closePanel().back().measure().panel!!.amount.amount)
        val closed = again.measure().closePanel()
        assertEquals(3, closed.measure().panel!!.amount.amount)
        assertEquals(two, closed.edit().measure().panel!!.amount)
    }

    @Test fun oldWallShowsLostCategoriesUntilTheUserRemovesThem() {
        val p = home.measure(Combination(counts = mapOf("删除了" to 2, "饮品" to 1)))
        assertTrue(p.panel!!.fromWall)
        assertEquals(setOf("删除了"), p.lostGroups)
        assertTrue(p.tune(p.panel!!.amount.adjust("删除了", 0)).lostGroups.isEmpty())
        assertEquals(home, p.closePanel())
    }

    @Test fun namedPresetStaysSeparateFromASingleUseAndIsEditedByExplicitAction() {
        val open = home.measure().tune(two.copy(name = "早班"))
        val saved = open.keepPreset()
        assertEquals(listOf("赶车","早班"), saved.lobby.active!!.presets.map { it.name })
        assertEquals(2, saved.lobby.active!!.defaultCombination.portions)
        val altered = saved.tune(two.adjust("饮品", 5))
        assertEquals(2, altered.closePanel().lobby.active!!.defaultCombination.portions)
        val removed = saved.removePreset("早班")
        assertEquals(Combination(), removed.lobby.active!!.defaultCombination)
        assertEquals(more, removed.lobby.active!!.presets.single())
        assertEquals(home, home.edit().measure().tune(two.copy(name="早班")).keepPreset().closePanel().cancel())
    }

    @Test fun newPresetsAndSelectionSurviveSavingAnOlderDishDraft() {
        val working = home.edit().change(EditBasket(menu.copy(name = "周一门口"), more)).back()
        val open = working.measure().tune(two.copy(name = "夜班")).keepPreset().closePanel()
        val saved = open.edit().save()
        assertEquals("周一门口", saved.lobby.active!!.name)
        assertEquals(listOf("赶车", "夜班"), saved.lobby.active!!.presets.map { it.name })
        assertEquals("夜班", saved.lobby.active!!.selected)
        val other = working.lobby.pickPreset(null)
        assertNull(MealPath(other).edit().save().lobby.active!!.selected)
        assertTrue(working.measure().removePreset("赶车").closePanel().edit().save().lobby.active!!.presets.isEmpty())
    }

    @Test fun equalCountsDoNotAliasTwoNamedPresetsOrTurnAManualEditIntoOne() {
        val a = Combination("赶车", mapOf("饮品" to 1))
        val b = a.copy(name = "周末")
        val start = MealPath(FamilyLobby().save(menu.copy(presets = listOf(a,b), selected = b.name)))
        val opened = start.measure()
        assertEquals(b, opened.panel!!.amount.combination)
        val resumed = MealPath(MenuCodec.decode(MenuCodec.encode(
            opened.tune(opened.panel!!.amount.copy(name = "输入中")).lobby))).measure()
        assertEquals(b, resumed.panel!!.amount.combination)
        val manual = resumed.panel!!.amount.adjust("饮品", 2).adjust("饮品", 1)
        assertEquals("", manual.combination.name)
        val saved = opened.tune(manual.copy(name = "放学")).keepPreset()
        assertEquals("放学", saved.panel!!.amount.combination.name)
        val clean = saved.removePreset(saved.panel!!.amount.combination.name)
        assertEquals(listOf(a, b), clean.lobby.active!!.presets)
        assertEquals("", clean.panel!!.amount.combination.name)
        val useOther = start.edit().measure().tune(PortionEdit.from(a)).toEditor()
        assertEquals(a, useOther.basket!!.plan)
        assertEquals(a.name, useOther.save().lobby.active!!.selected)
    }

    @Test fun incomingCopyKeepsLocalChoicesEditsAndTheOtherMealsIntactAfterRestart() {
        val edit = home.edit().change(EditBasket(menu.copy(name = "东巷（2）"), more, writing = "没写完"))
        val interrupted = edit.measure().tune(two)
        val before = MealPath(MenuCodec.decode(MenuCodec.encode(interrupted.lobby))).edit()
        val copy = menu.copy(id = "from-file")
        val preview = before.previewImport(copy)
        assertEquals("东巷（3）", preview.name)
        assertEquals(listOf(menu), before.lobby.menus)
        val received = requireNotNull(before.importCopy(preview))
        assertNull(received.basket)
        assertNull(received.panel)
        val saved = MenuCodec.decode(MenuCodec.encode(received.lobby))
        assertEquals(listOf(menu, preview), saved.menus)
        assertEquals(preview, saved.active)
        assertEquals(more, saved.active!!.defaultCombination)
        assertEquals(edit.basket, saved.begin(id = menu.id))
        assertEquals(before.lobby.tuning, saved.tuning)
        assertEquals(before.lobby.rules, saved.rules)
        assertNull(received.importCopy(preview))
    }

    @Test fun importedDinnerKeepsItsMealAndDoesNotUseAnEmptyEditorsProvisionalName() {
        val dinner = menu.copy(id = "supper", meal = Meal.DINNER)
        val editing = home.edit()
        assertEquals(dinner, editing.previewImport(dinner))
        val received = requireNotNull(editing.importCopy(dinner))
        assertEquals(Meal.DINNER, received.lobby.meal)
        assertEquals(dinner, received.lobby.active)
        assertEquals(menu, received.lobby.copy(meal = Meal.BREAKFAST).active)
        val empty = MealPath(FamilyLobby()).edit()
        val unnamed = menu.copy(id = "first-copy", name = "早餐菜单")
        assertEquals(unnamed, empty.previewImport(unnamed))
        assertTrue(requireNotNull(empty.importCopy(unnamed)).lobby.drafts.isEmpty())
    }

    @Test fun importNeverOverwritesAStoredIdOrNameOrTakesOverAnAdjustment() {
        val newId = menu.copy(id = "not-yet-saved")
        val draft = EditBasket(newId.copy(name = "南门"), more)
        val editing = home.copy(lobby = home.lobby.edit(draft))
        assertNull(editing.importCopy(menu.copy(name = "不同名字")))
        assertNull(editing.importCopy(newId.copy(name = "冲突草稿")))
        assertNull(editing.importCopy(menu.copy(id = "another-id")))
        val clean = newId.copy(id = "new", name = "新的一套")
        assertNull(editing.measure().supply().importCopy(clean))
    }

    @Test fun copySuffixFitsTheFileLimitWithoutSplittingAnEmoji() {
        val longName = "面".repeat(4092) + "🍜好吃"
        val current = menu.copy(name = longName)
        val again = MealPath(FamilyLobby().save(current)).previewImport(current.copy(id = "new"))
        assertEquals("面".repeat(4092) + "（2）", again.name)
    }

    @Test fun selectingAPresetAtHomeCannotRestoreItsNameToADraftThatRemovedIt() {
        val left = home.edit().measure().removePreset("赶车").closePanel().back()
        val book = left.lobby.pickPreset(null).pickPreset("赶车")
        assertEquals("赶车", book.active!!.selected)
        assertNull(book.begin().menu.selected)
        val stale = book.begin().let { it.copy(menu = it.menu.copy(selected = "赶车")) }
        val restored = MenuCodec.decode(MenuCodec.encode(book.edit(stale)))
        assertNull(restored.begin().menu.selected)
        MenuArchive.write(java.io.ByteArrayOutputStream(), restored.begin().menu, emptyList()) { error("无照片") }
    }

    @Test fun savedRecipeThatNeedsADeletedCategoryCannotUndoDraftMigration() {
        val without = requireNotNull(home.edit().basket!!.removeCategory("饮品",
            mapOf(CURRENT_PLAN to null, 0 to null)))
        val updated = Combination("饮品单", mapOf("饮品" to 1))
        val saved = menu.copy(presets = listOf(more, updated), selected = updated.name)
        val book = home.lobby.edit(without).updatePresets(saved)
        assertEquals(saved, book.active)
        assertEquals(without, book.begin())
        val migrated = without.menu.presets.single()
        val stale = without.copy(menu = without.menu.copy(
            presets = listOf(migrated, updated), selected = updated.name), plan = updated)
        val restored = MenuCodec.decode(MenuCodec.encode(book.edit(stale)))
        assertEquals(saved, restored.active)
        val repaired = restored.begin()
        assertEquals(listOf(migrated), repaired.menu.presets)
        assertNull(repaired.menu.selected)
        assertFalse("饮品" in repaired.plan.counts)
        MenuArchive.write(java.io.ByteArrayOutputStream(), repaired.menu, emptyList()) { error("无照片") }
    }
}
