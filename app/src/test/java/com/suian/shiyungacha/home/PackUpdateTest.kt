package com.suian.shiyungacha

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.CRC32
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class PackUpdateTest {
    @get:Rule val temp = TemporaryFolder()
    private val folder get() = File(temp.root, "packs")
    private val egg = "lake:food/egg"
    private val base = "@lake/stand"
    private val dir = "assets/lake/food/egg/"
    private val definition = dir + "food.json"
    private val picture = dir + "preview.webp"
    private fun open() = PackStore(folder) { _, _ -> }

    private fun pack(
        version: String = "1.0.0", author: String = "甲", id: String = base,
        name: String? = "茶叶蛋", groups: String = "蛋品", art: String? = null,
    ) = ByteArrayOutputStream().also { output ->
        ZipOutputStream(output).use { zip ->
            fun put(path: String, text: String) {
                zip.putNextEntry(ZipEntry(path))
                zip.write(text.encodeToByteArray())
                zip.closeEntry()
            }
            put("manifest.json", """{"format":1,"id":"$id","name":"小摊","version":"$version","authors":["$author"]}""")
            if (name != null) put(definition, """{"name":"$name","categories":["$groups"]}""")
            if (art != null) put(picture, art)
        }
    }.toByteArray()

    private fun PackStore.add(data: ByteArray, position: Int? = 0) =
        preview(data.inputStream()).use { install(it, position) }

    private fun PackStore.replace(data: ByteArray) =
        preview(data.inputStream(), compareUpdates = true).use { install(it) }

    @Test fun replacingArtworkDoesNotRenameAnUneditedDishBeforeConfirmation() {
        val store = open()
        val first = store.add(pack(art = "旧签面"))
        val menu = FamilyLobby().begin().menu
        val picked = menu.stock(library = first).single().rememberSource(first)
        val saved = menu.copy(dishes = listOf(picked))
        val next = store.replace(pack(name = "五香卤蛋", art = "新签面"))

        val refreshed = saved.followPacks(next).dishes.single()
        assertEquals("茶叶蛋", refreshed.name)
        assertEquals("新签面", next.preview(refreshed.foodId!!)!!.decodeToString())
        assertNotEquals(picked.reference, refreshed.reference)
    }

    // 这些样例都只有一道蛋。除了本次生效的来源，菜单、个人修改和其他状态必须完全不变。
    private fun FamilyLobby.withEggSource(id: String, art: Pair<String, String>? = null): FamilyLobby {
        val source = MenuPackHint(id, "小摊", "1.0.0", null)
        val preview = if (art == null) emptyMap() else {
            val bytes = art.second.encodeToByteArray()
            val entry = bytes.size.toLong() to CRC32().apply { update(bytes) }.value
            mapOf("preview.webp" to source.copy(id = art.first, entry = entry))
        }
        val reference = MenuReference(source, preview)
        return copy(menus = menus.map { menu ->
            menu.copy(dishes = listOf(menu.dishes.single().copy(reference = reference)))
        })
    }

    @Test fun oldMenusKeepLocalEditsEvenWhenLaterPackageNamesCoincide() {
        val store = open()
        val first = store.add(pack())
        val extra = MenuCategory("local", "家常")
        val own = MenuDish("one", "爸的卤蛋", groups = setOf("蛋品", extra.id),
            flavors = setOf("清淡"), foodId = egg)
        val written = MenuDish("two", "茶叶蛋", photo = "mine.jpg")
        val menu = MealMenu("kitchen", Meal.BREAKFAST, "工作日", categoriesFor(Meal.BREAKFAST) + extra,
            listOf(own, written))
        val writing = EditBasket(menu, Combination(), writing = "手写一半")
        val before = FamilyLobby().save(menu).edit(writing.toggleDish(own)).followPacks(first)
        val coincident = store.replace(pack(name = "爸的卤蛋"))
        val again = store.replace(pack(name = "别家卤蛋", groups = "点心"))
        val updated = MenuCodec.decode(MenuCodec.encode(before.followPacks(coincident))).followPacks(again)
        val proposal = updated.dishUpdates(again).single()
        assertTrue(proposal.defaults.isEmpty())
        val mine = updated.resolveDishUpdate(proposal, emptySet())
        assertEquals(setOf("蛋品", "local"), mine.active!!.dishes.first().groups)
        assertFalse(mine.hasDishUpdates(again))
        val accepted = updated.resolveDishUpdate(proposal, setOf("menu.category"))
        val selected = accepted.active!!.dishes
        assertEquals("爸的卤蛋", selected.first().name)
        assertEquals(own.flavors, selected.first().flavors)
        assertEquals(setOf("点心"), selected.first().groups)
        assertTrue(extra in accepted.active!!.categories)
        assertEquals(written, selected.last())
        assertEquals(before.drafts, accepted.drafts)
        assertEquals("爸的卤蛋", accepted.latestDraft!!.looseDishes().single().name)
        assertEquals("手写一半", accepted.latestDraft!!.writing)
        assertSame(accepted, accepted.resolveDishUpdate(proposal, emptySet()))
        assertFalse(accepted.hasDishUpdates(again))
    }

    @Test fun aPreviewOnlyReplacementDoesNotSuggestCategoriesAndAMissingDefinitionIsNotAnEmptySuggestion() {
        val store = open()
        val original = store.add(pack(art = "浅"))
        val menu = FamilyLobby().begin().menu
        val selected = menu.stock(emptyList(), library = original).single()
        val before = FamilyLobby().save(menu.copy(dishes = listOf(selected)))
        val after = store.replace(pack(art = "浓"))
        assertEquals("浓", after.preview(egg)!!.decodeToString())
        assertEquals(before.withEggSource(base, base to "浓"), before.followPacks(after))
        assertFalse(before.hasDishUpdates(after))
        val off = store.apply(after, after.order.place(base, null))
        assertFalse(before.hasDishUpdates(off))
        assertEquals(before, before.followPacks(off))
    }

    @Test fun anAlreadyMatchedRecommendationCannotReappearWhenOnlyTheUserEditsLater() {
        val store = open()
        val first = store.add(pack())
        val menu = FamilyLobby().begin().menu
        val picked = menu.stock(emptyList(), library = first).single().copy(groups = setOf("点心"))
        val before = FamilyLobby().save(menu.copy(dishes = listOf(picked)))
        val next = store.replace(pack(groups = "点心"))
        val matched = before.followPacks(next)
        assertFalse(matched.hasDishUpdates(next))
        val saved = matched.active!!
        val user = matched.save(saved.copy(dishes = listOf(saved.dishes.single().copy(groups = setOf("主食")))))
        assertFalse(user.followPacks(next).hasDishUpdates(next))
    }

    @Test fun compareReportsOnlyWinningChangesAndRollbackAlsoRequiresConfirmation() = runBlocking {
        val store = open()
        store.add(pack(art = "初版"))
        val current = store.add(pack(id = "@lake/cover", name = "上层"))
        val state = PackTransferState()
        state.load(store)
        state.show()
        state.pick {}
        state.preview(store) { pack(name = "下层", groups = "小吃").inputStream() }
        val shown = state.page as PackPage.Preview
        val diff = shown.review.comparison!!
        assertEquals(setOf(definition), diff.changed)
        assertEquals(setOf(picture), diff.removed)
        assertEquals(setOf(picture), diff.effective)
        val variant = DishVariant("warm", setOf("shiyun:tag/sweet"), appearance = VariantAppearance(foodId = egg))
        val withEgg = FamilyLobby().begin().menu.copy(dishes = listOf(MenuDish("one", "蛋", variants = listOf(variant))))
        assertEquals(listOf(withEgg), diff.affectedMenus(current, FamilyLobby().save(withEgg)))
        assertEquals("上层", diff.next.foods.getValue(egg).name)
        assertSame(current, state.library)
        state.confirm(store, shown)
        assertNull(store.open().preview(egg))
        state.previewPrevious(store, base)
        val back = state.page as PackPage.Preview
        assertEquals(setOf(picture), back.review.comparison!!.added)
        assertTrue(back.review.rollback)
        state.dismiss(back)
        assertNull(store.open().preview(egg))
        state.previewPrevious(store, base)
        state.confirm(store, state.page as PackPage.Preview)
        assertEquals(PackPage.ListPacks, state.page)
        assertEquals(current.order, state.library!!.order)
        assertEquals("初版", open().open().preview(egg)!!.decodeToString())
    }

    @Test fun twoMenusReviewOnlyWinningChangesChoosingTheirOwnNamesAndCategories() {
        val store = open()
        val original = store.add(pack())
        val menu = FamilyLobby().begin().menu
        val dish = menu.stock(emptyList(), library = original).single()
        val quick = Combination("赶车", mapOf("蛋品" to 1))
        val saved = menu.copy(dishes = listOf(dish), presets = listOf(quick), selected = quick.name)
        val second = saved.copy(id = "other", name = "周末")
        val renamed = EditBasket(second, quick).writeDish(dish)
            .copy(writing = "我家的蛋").acceptDish()!!.menu
        val first = FamilyLobby().save(saved).save(renamed)
        val covered = store.add(pack(id = "@lake/cover"))
        val artwork = store.add(pack(id = "@lake/skin", name = null, art = "签面"))
        val replacement = store.replace(pack(version = "2.0.0", name = "卤蛋", groups = "小吃"))
        for (view in listOf(covered, artwork, replacement)) {
            val art = if (view === covered) null else "@lake/skin" to "签面"
            assertEquals(first.withEggSource("@lake/cover", art), first.followPacks(view))
            assertFalse(first.hasDishUpdates(view))
        }
        val visible = store.apply(replacement, replacement.order.place("@lake/cover", null))
        val updated = first.followPacks(visible)
        assertEquals(listOf("茶叶蛋", "我家的蛋"), updated.menus.map { it.dishes.single().name })
        for (m in updated.menus) {
            assertEquals(setOf("蛋品"), m.dishes.single().groups)
            assertEquals(saved.categories, m.categories)
            assertEquals(quick, m.defaultCombination)
        }
        val restart = MenuCodec.decode(MenuCodec.encode(updated))
        val changes = restart.dishUpdates(open().open())
        assertEquals(listOf(saved.id, second.id), changes.map { it.menu.id })
        for (change in changes) {
            val category = change.fields.single { it.key == "menu.category" }
            assertEquals(setOf("蛋品"), category.before)
            assertEquals(setOf("小吃"), category.after)
            assertEquals(listOf(quick), change.affectedPlans(change.defaults))
        }
        assertEquals(setOf("name", "menu.category"), changes.first().defaults)
        assertEquals(setOf("menu.category"), changes.last().defaults)
        val partial = restart.resolveDishUpdate(changes.first(), changes.first().defaults)
        val moved = partial.menus.first()
        assertEquals("卤蛋", moved.dishes.single().name)
        assertEquals(setOf(moved.categories.single { it.name == "小吃" }.id), moved.dishes.single().groups)
        assertTrue(moved.categories.containsAll(saved.categories))
        assertEquals(quick, moved.defaultCombination)
        assertEquals(second.id, partial.dishUpdates(visible).single().menu.id)
        val kept = partial.resolveDishUpdate(changes.last(), emptySet())
        assertFalse(MenuCodec.decode(MenuCodec.encode(kept)).hasDishUpdates(open().open()))
        assertEquals(setOf("蛋品"), kept.active!!.dishes.single().groups)
        val rolledBack = store.previewPrevious(visible, base).use { store.install(it) }
        val reverted = kept.followPacks(rolledBack)
        assertEquals(listOf("卤蛋", "我家的蛋"), reverted.menus.map { it.dishes.single().name })
        assertEquals(moved.dishes.single().groups, reverted.menus.first().dishes.single().groups)
        val back = reverted.dishUpdates(rolledBack)
        assertEquals(saved.id, back.single { row -> row.fields.any { it.key == "menu.category" } }.menu.id)
        assertTrue(back.single { it.menu.id == second.id }.defaults.isEmpty())
    }

    @Test fun coldRestartKeepsOnlyTheLastRollbackCopyEvenForADisabledDowngrade() {
        val store = open()
        store.add(pack(), position = null)
        val high = store.replace(pack(version = "2.0.0", art = "二版"))
        val older = store.replace(pack(version = "0.5.0", art = "半版"))
        assertEquals(listOf(base), older.order.disabled)
        assertTrue(older.foods.isEmpty())
        val cold = open()
        val replaced = cold.open()
        assertEquals("0.5.0", replaced.disabled.single().manifest.version)
        assertEquals(setOf(high.disabled.single().file, older.disabled.single().file),
            folder.listFiles()!!.filter { it.extension == "sypack" }.toSet())
        cold.previewPrevious(replaced, base).use { assertTrue(it.rollback) }
        val restored = cold.previewPrevious(replaced, base).use { cold.install(it) }
        assertEquals("2.0.0", restored.disabled.single().manifest.version)
        assertNull(restored.preview(egg))
        val enabled = cold.apply(restored, restored.order.place(base, 0))
        assertEquals("二版", enabled.preview(egg)!!.decodeToString())
        assertEquals(enabled.previous, open().open().previous)
        cold.apply(enabled, enabled.order.remove(base))
        assertTrue(open().open().previous.isEmpty())
        assertEquals(listOf("index.json"), folder.list()!!.toList())
    }

    @Test fun sameVersionDifferentAuthorNeedsASeparateConfirmationAndKeepsRank() = runBlocking {
        val store = open()
        store.add(pack())
        val original = store.add(pack(id = "@lake/skin", name = null, art = "签面"))
        val state = PackTransferState()
        state.load(store)
        state.show()
        suspend fun show(): PackPage.Preview {
            state.pick {}
            state.preview(store) { pack(author = "乙", name = "卤蛋").inputStream() }
            val page = state.page
            assertTrue((page as? PackPage.Failure)?.reason, page is PackPage.Preview)
            return page as PackPage.Preview
        }
        val shown = show()
        assertEquals(listOf("甲"), shown.review.base.installed.getValue(base).manifest.authors)
        assertEquals(listOf("乙"), shown.review.pack.manifest.authors)
        state.dismiss(shown)
        assertSame(original, store.open())
        assertFalse(shown.review.pack.file.exists())
        val confirmed = show()
        state.confirm(store, shown)
        assertSame(confirmed, state.page)
        state.confirm(store, confirmed)
        assertEquals(PackPage.ListPacks, state.page)
        val updated = open().open()
        assertEquals(original.order, updated.order)
        assertEquals("卤蛋", updated.foods.getValue(egg).name)
        assertEquals("签面", updated.preview(egg)!!.decodeToString())
        assertEquals(1, updated.candidates(definition).size)
    }

    @Test fun invalidUpdateInterruptedIndexSwitchAndStaleReviewLeaveBothVersionsUsable() {
        val store = open()
        store.add(pack(art = "一版"))
        val valid = store.replace(pack(version = "2.0.0", name = "卤蛋", art = "二版"))
        val broken = pack(version = "3.0.0").copyOf(100)
        assertThrows(PackError::class.java) { store.replace(broken) }
        store.preview(pack(version = "3.0.0").inputStream(), compareUpdates = true).use {
            it.pack.file.writeBytes(broken)
            assertThrows(PackError::class.java) { store.install(it) }
        }
        assertSame(valid, store.open())
        // 文件已经搬入，索引原子替换前进程中断；启动时不能启用这份孤立的新包。
        val orphan = File(folder, "pack-interrupted.sypack").apply { writeBytes(pack(version = "3.0.0")) }
        File(folder, "index-1.part").writeText("{")
        val cold = open()
        val after = cold.open()
        assertFalse(orphan.exists())
        assertEquals("二版", after.preview(egg)!!.decodeToString())
        cold.previewPrevious(after, base).use { review ->
            val moved = cold.apply(after, after.order.place(base, null))
            assertThrows(PackError::class.java) { cold.install(review) }
            assertSame(moved, cold.open())
        }
        val restart = open()
        val old = restart.previewPrevious(restart.open(), base).use { restart.install(it) }
        assertEquals("一版", old.disabled.single().bytes(picture).decodeToString())
        old.previous.getValue(base).writeBytes(broken)
        val intact = open()
        assertThrows(PackError::class.java) { intact.previewPrevious(intact.open(), base) }
        assertEquals("1.0.0", intact.open().disabled.single().manifest.version)
    }
}
