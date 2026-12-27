package com.suian.shiyungacha

/** 进入编辑后即使还未打字就被中断，仍可从原记录继续。 */
internal fun beginCorrection(ledger: MealLedger, meal: JournalMeal): JournalCorrection? {
    val draft = ledger.draft(meal.stamp)
    if (draft == null && !ledger.saveDraft(meal.stamp, meal.dishes)) return null
    return JournalCorrection(meal, draft ?: meal.dishes)
}

/** 更正以食记行序定位，不用同名菜互相替换。输入未完成时仍可保留草稿。 */
internal data class JournalCorrection(val meal: JournalMeal, val rows: List<JournalDish> = meal.dishes) {
    fun maxQuantity(index: Int) = maxOf(999, meal.dishes[index].quantity)

    val valid get() = rows.size == meal.dishes.size && rows.indices.all { i ->
        val row = rows[i]
        row.name.hasVisibleName() && row.category.orEmpty().hasVisibleName() &&
            row.quantity in 1..maxQuantity(i)
    }

    fun replace(index: Int, row: JournalDish) = copy(rows = rows.toMutableList().also {
        it[index] = row.copy(name = row.name.singleLineName(), category = row.category?.singleLineName())
    })
}
