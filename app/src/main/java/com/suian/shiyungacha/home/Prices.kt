package com.suian.shiyungacha

import org.json.JSONObject

internal fun JSONObject.money(field: String): Long? {
    if (isNull(field)) return null
    val amount = get(field)
    require((amount is Int || amount is Long) && (amount as Number).toLong() >= 0) { "金额应为非负整数分" }
    return amount.toLong()
}

private val yuan = Regex("""[0-9]+(?:\.[0-9]{1,2})?""")

/** 输入与展示都不经过浮点数。未填和输入有误由表单根据原文区分。 */
internal fun parseYuan(text: String): Long? {
    val value = text.trim()
    if (!yuan.matches(value)) return null
    val cents = value.substringAfter('.', "").padEnd(2, '0')
    return (value.substringBefore('.') + cents).toLongOrNull()
}

internal fun fenInput(fen: Long?): String {
    if (fen == null) return ""
    val cents = fen % 100
    return if (cents == 0L) (fen / 100).toString() else "${fen / 100}.${cents.toString().padStart(2, '0')}"
}

internal fun formatFen(fen: Long) = "¥" + fenInput(fen)

internal fun Iterable<Long?>.totalFen(): Long? {
    var sum = 0L
    for (amount in this) {
        if (amount == null || amount < 0 || amount > Long.MAX_VALUE - sum) return null
        sum += amount
    }
    return sum
}
