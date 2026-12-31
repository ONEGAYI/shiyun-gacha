package com.suian.shiyungacha

/** 进入编辑后即使还未打字就被中断，仍可从原记录继续。 */
internal fun beginCorrection(ledger: MealLedger, meal: JournalMeal): JournalCorrection? {
    val record = ledger.record(meal.stamp) ?: return null
    val editor = JournalCorrection(meal, record.draft ?: meal.dishes,
        record.draftActual ?: fenInput(record.actualFen))
    return editor.takeIf { record.draft != null || it.saveDraft(ledger) }
}

/** 更正以食记行序定位，不用同名菜互相替换。输入未完成时仍可保留草稿。 */
internal data class JournalCorrection(
    val meal: JournalMeal,
    val rows: List<JournalDish> = meal.dishes,
    val actualInput: String = fenInput(meal.actualFen),
) {
    fun maxQuantity(index: Int) = maxOf(999, meal.dishes[index].quantity)

    private val actualFen = parseYuan(actualInput)
    val invalidAmount = actualInput.isNotBlank() && actualFen == null
    val valid get() = !invalidAmount && rows.size == meal.dishes.size && rows.indices.all { i ->
        val row = rows[i]
        row.name.hasVisibleName() && row.category.orEmpty().hasVisibleName() &&
            row.quantity in 1..maxQuantity(i)
    }

    fun replace(index: Int, row: JournalDish) = copy(rows = rows.toMutableList().also {
        it[index] = row.copy(name = row.name.singleLineName(), category = row.category?.singleLineName())
    })

    fun saveDraft(ledger: MealLedger) = ledger.saveDraft(meal.stamp, rows, actualInput)

    fun save(ledger: MealLedger) = valid && ledger.correct(meal.stamp, rows, actualFen)
}
