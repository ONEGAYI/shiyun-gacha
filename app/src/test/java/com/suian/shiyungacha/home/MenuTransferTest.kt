package com.suian.shiyungacha

import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test

class MenuTransferTest {
    private val meal = MealMenu("copy-id", Meal.DINNER, "周末", listOf(MenuCategory("饭", "饭")),
        dishes = listOf(MenuDish("rice", "焖饭", groups = setOf("饭"), photo = "photos/1.jpg")),
        presets = listOf(Combination("两个人", mapOf("饭" to 2))), selected = "两个人")
    private val parcel = MenuParcel(meal, mapOf("photos/1.jpg" to byteArrayOf(7)))

    private suspend fun MenuTransferState.install(review: TransferPage.Preview, save: (MealMenu) -> Boolean) =
        confirm(review, save) { input, commit -> commit(input.menu) }

    @Test fun previewShowsThePreparedNameAndOnlyThisConfirmationCanInstallItOnce() = runBlocking {
        val state = MenuTransferState()
        state.pick(null) { assertNull(it) }
        state.preview({ it.copy(name = "周末 2") }) { parcel }
        val review = state.page as TransferPage.Preview
        assertEquals("周末", review.originalName)
        assertEquals(meal.copy(name = "周末 2"), review.parcel.menu)
        assertSame(parcel.photos, review.parcel.photos)

        val installed = mutableListOf<MealMenu>()
        state.confirm(review, installed::add) { input, commit ->
            assertSame(review.parcel, input)
            state.install(review) { fail("正在导入，不能再提交"); false }
            commit(input.menu)
        }
        state.install(review) { fail("已完成，不能重复导入"); false }
        assertEquals(listOf(review.parcel.menu), installed)
        assertNull(state.page)
    }

    @Test fun duplicateNamesFromOlderFilesAreNumberedBeforeReviewAndKeepTheirPhoto() = runBlocking {
        val state = MenuTransferState()
        val duplicate = MenuDish("other", "焖饭", foodId = "home:food/rice")
        val source = parcel.copy(menu = meal.copy(dishes = listOf(duplicate) + meal.dishes))
        state.pick(null) {}
        state.preview({ it }) { source }
        val review = state.page as TransferPage.Preview
        assertEquals(1, review.renamedDishes)
        assertEquals(listOf("焖饭", "焖饭（2）"), review.parcel.menu.dishes.map { it.name })
        assertEquals("焖饭", source.menu.dishes.last().name)
        state.install(review) {
            assertEquals(review.parcel.menu, it)
            assertEquals("photos/1.jpg", it.dishes.last().photo)
            true
        }
        assertNull(state.page)
    }

    @Test fun exportFreezesOnlyTheSelectedMenuAndConsumesOneDocumentResult() = runBlocking {
        val state = MenuTransferState()
        val draft = EditBasket(meal.copy(name = "周末/家宴"), Combination(counts = mapOf("饭" to 5)),
            writing = "未写完").toggleDish(MenuDish("loose", "没选的菜"))
            .toggleDish(MenuDish("loose", "没选的菜"))
        var suggested: String? = null
        state.pick(draft.menu) { suggested = it }
        assertEquals("食运-周末_家宴.zip", suggested)
        state.pick(meal) { fail("不能覆盖等待中的菜单") }
        state.preview({ it }) { error("导出时不接收打开文件的结果") }
        var written: MealMenu? = null
        assertTrue(state.export {
            written = it
            assertFalse(state.export { fail("重复的选取结果") })
        })
        assertEquals(meal.copy(name = "周末/家宴"), written)
        assertFalse(state.export { fail("没有待导出的菜单") })
        assertNull(state.page)
    }

    @Test fun cancelAtThePickerOrPreviewDropsTheRequestAndLateResultsCannotChangeAnotherMenu() = runBlocking {
        val state = MenuTransferState()
        state.pick(meal) {}
        state.cancelPick()
        assertNull(state.page)
        state.pick(null) {}
        assertFalse(state.export { fail("不能把上个结果写给另一套菜单") })
        state.preview({ it }) { parcel }
        val cancelled = state.page as TransferPage.Preview
        state.dismiss(cancelled)
        assertNull(state.page)

        state.pick(null) {}
        state.preview({ it }) { parcel }
        val next = state.page as TransferPage.Preview
        state.dismiss(cancelled)
        state.install(cancelled) { fail("不能提交旧预览"); false }
        assertSame(next, state.page)
        state.dismiss(next)
        state.pick(null) {}
        state.cancelPick()
        state.preview({ it }) { error("已取消，不读取文件") }
        assertNull(state.page)
    }

    @Test fun failedPickerOrFileOperationIsRetryableWithoutShowingAPrivatePath() = runBlocking {
        val state = MenuTransferState()
        val path = "content://provider/private/file.zip"
        state.pick(meal) { throw SecurityException(path) }
        val pickerError = state.page as TransferPage.Failure
        assertFalse(pickerError.message.contains(path))
        assertSame(meal, pickerError.source)
        state.retry(pickerError) { assertEquals("食运-周末.zip", it) }
        assertFalse(state.export { throw java.io.IOException(path) })
        val writeError = state.page as TransferPage.Failure
        assertFalse(writeError.message.contains(path))
        state.retry(writeError) {}
        assertTrue(state.export { assertEquals(meal, it) })

        state.pick(null) {}
        state.preview({ it }) { throw MenuFileError("菜单文件不完整") }
        val readError = state.page as TransferPage.Failure
        assertEquals("菜单文件不完整", readError.message)
        state.retry(readError) { assertNull(it) }
        state.preview({ it }) { parcel }
        assertTrue(state.page is TransferPage.Preview)
    }

    @Test fun failedOrInterruptedInstallKeepsExactlyTheReviewedCopyUntilRetry() = runBlocking {
        val state = MenuTransferState()
        state.pick(null) {}
        state.preview({ it.copy(name = "周末 3") }) { parcel }
        val original = state.page as TransferPage.Preview
        state.install(original) { false }
        val retry = state.page as TransferPage.Preview
        assertFalse(retry.error.isNullOrEmpty())
        state.install(original) { fail("旧按钮不能触发重试"); false }
        try {
            state.confirm(retry, { fail("提交前已取消"); false }) { _, _ -> throw CancellationException() }
            fail("不能吞掉协程取消")
        } catch (_: CancellationException) {
            val interrupted = state.page as TransferPage.Preview
            assertFalse(interrupted.error.isNullOrEmpty())
            assertSame(original.parcel, interrupted.parcel)
            state.install(interrupted) { true }
        }
        assertNull(state.page)
    }

    @Test fun cancellationOnTheWayBackFromASuccessfulCommitMustNotOfferToInstallAgain() = runBlocking {
        val state = MenuTransferState()
        state.pick(null) {}
        state.preview({ it }) { parcel }
        val review = state.page as TransferPage.Preview
        val installed = mutableListOf<MealMenu>()
        try {
            state.confirm(review, installed::add) { input, commit ->
                assertTrue(commit(input.menu))
                throw CancellationException()
            }
            fail("必须向上传播取消")
        } catch (_: CancellationException) {
            assertEquals(listOf(meal), installed)
            assertNull(state.page)
        }
    }

    @Test fun leavingASlowReadLetsTheUserStartOverEvenIfTheProviderReturnsLate() = runBlocking {
        val state = MenuTransferState()
        state.pick(null) {}
        val provider = CompletableDeferred<Unit>()
        var prepared = false
        val read = launch(start = CoroutineStart.UNDISPATCHED) {
            state.preview({ prepared = true; it }) {
                withContext(NonCancellable) { provider.await() }
                parcel
            }
        }
        state.dismiss(state.page as TransferPage.Busy)
        val afterCancel = state.page
        state.pick(meal) {}
        provider.complete(Unit)
        read.join()
        assertNull(afterCancel)
        assertTrue(read.isCancelled)
        assertFalse(prepared)
        assertTrue(state.export { assertSame(meal, it) })
    }

    @Test fun exportDisclosesOnlyThePhotoFacesThatWillTravelAndSupportsAnEmptyMenu() = runBlocking {
        val shared = meal.copy(dishes = meal.dishes + meal.dishes.single().copy(id = "second", name = "菜饭"))
        assertEquals("导出 2 道菜 · 1 套搭配 · 含 1 张照片", shared.exportSummary)
        val plain = meal.copy(dishes = listOf(MenuDish("tea", "清茶")))
        assertEquals("导出 1 道菜 · 1 套搭配", plain.exportSummary)
        val empty = meal.copy(dishes = emptyList())
        assertEquals("还没选菜，也可以导出分类和常用搭配。", empty.exportSummary)
        val state = MenuTransferState()
        state.pick(empty) { assertEquals("食运-周末.zip", it) }
        assertTrue(state.export { assertEquals(empty, it) })
    }

    @Test fun exportAsksOncePerFileAndRetryCannotChangeTheChoiceOrDropTheBudget() = runBlocking {
        val priced = meal.copy(dishes = listOf(MenuDish("drink", "豆浆", priceFen = 305L, variants = listOf(
            DishVariant("ice", setOf("cold"), appearance = VariantAppearance(photo = "a.jpg")),
            DishVariant("steam", setOf("hot"), priceFen = 0L),
        ), defaultVariantId = "steam")), facets = listOf(DishFacet("temp", "温度", mapOf("hot" to "热", "cold" to "冰"))),
            presets = listOf(meal.defaultCombination.copy(budgetFen = 0L)))
        assertTrue(priced.exportSummary.contains("2 种规格"))
        assertTrue(priced.exportSummary.contains("含 1 张照片"))
        val state = MenuTransferState()
        for (include in listOf(true, false)) {
            state.pick(priced) { fail("要先决定是否附带价格") }
            val choice = state.page as TransferPage.PriceChoice
            assertFalse(choice.includePrices)
            choice.includePrices = include
            state.continueExport(choice) { assertEquals("食运-周末.zip", it) }
            state.continueExport(choice) { fail("同一份选择不能开两次文件管理器") }
            assertFalse(state.export { throw java.io.IOException() })
            val retry = state.page as TransferPage.Failure
            choice.includePrices = !include
            state.retry(retry) {}
            assertTrue(state.export { copy ->
                val dish = copy.dishes.single()
                assertEquals(if (include) 305L else null, dish.priceFen)
                assertEquals(if (include) 0L else null, dish.variants.last().priceFen)
                assertEquals(0L, copy.defaultCombination.budgetFen)
                assertEquals("steam", dish.defaultVariantId)
            })
        }
        val rowOnly = priced.copy(dishes = listOf(priced.dishes.single().copy(priceFen = null)))
        state.pick(rowOnly) { fail("只填了免费规格也要先问") }
        val cancelled = state.page as TransferPage.PriceChoice
        state.dismiss(cancelled)
        state.continueExport(cancelled) { fail("取消不能写文件") }
        assertNull(state.page)
    }
}
