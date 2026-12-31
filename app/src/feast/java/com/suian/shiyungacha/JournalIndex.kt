package com.suian.shiyungacha

import java.time.Instant
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.YearMonth
import java.time.ZoneId
import java.util.TreeMap

internal data class JournalDish(val category: String?, val name: String, val quantity: Int)

internal data class JournalMeal(
    val stamp: Long,
    val time: LocalDateTime,
    val pool: String?,
    val dishes: List<JournalDish>,
    private val order: TableOrder? = null,
    val actualFen: Long? = null,
) {
    // 预计合计只认原桌，不能拿更正后的份数或今天的菜单反推。
    val estimatedFen get() = order?.estimatedFen
    val showAmounts = actualFen != null || order?.seats?.any { it.priceFen != null || it.variantLabel != null } == true
    private val lines by lazy { order?.receiptLines()?.toList().orEmpty() }

    fun summary() = dishes.indices.joinToString("、") { i ->
        val dish = dishes[i]
        val seat = if (showAmounts) lines.getOrNull(i)?.first else null
        val label = seat?.takeIf { it.name == dish.name }?.variantLabel
        dish.name + label?.let { "（$it）" }.orEmpty() + if (dish.quantity == 1) "" else "×${dish.quantity}"
    }

    fun detail(index: Int): String? {
        if (!showAmounts) return null
        val (seat, quantity) = lines.getOrNull(index) ?: return null
        val current = dishes[index]
        val original = if (seat.name == current.name && quantity == current.quantity) null else
            "原记 ${seat.name}" + if (quantity == 1) "" else "×$quantity"
        val price = seat.priceFen?.let { "${formatFen(it)} / 份" } ?: "未标价"
        return listOfNotNull(original, seat.variantLabel, price).joinToString(" · ")
    }
}

/** 以确认时的快照建索引。日期倒序，同日按时间戳正序，夏令时回拨也不改变先后。 */
internal class JournalIndex(meals: List<JournalMeal>) {
    private val days = TreeMap<LocalDate, MutableList<JournalMeal>>(reverseOrder())

    constructor(entries: Map<String, *>, integrated: Boolean, zone: ZoneId) :
        this(entries.mapNotNull { (key, value) -> decode(key, value, integrated, zone) })

    init {
        meals.sortedBy(JournalMeal::stamp)
            .groupByTo(days) { it.time.toLocalDate() }
    }

    val latest: LocalDate? = days.firstEntry()?.key

    fun allMeals(): List<JournalMeal> = days.values.flatten().sortedBy(JournalMeal::stamp)

    fun day(date: LocalDate): List<JournalMeal> = days[date].orEmpty()

    fun dateOf(stamp: Long) = days.entries.firstOrNull { (_, meals) ->
        meals.any { it.stamp == stamp }
    }?.key

    fun month(month: YearMonth): Map<LocalDate, List<JournalMeal>> =
        days.subMap(month.atEndOfMonth(), true, month.atDay(1), true)
}

private fun decode(key: String, value: Any?, integrated: Boolean, zone: ZoneId): JournalMeal? {
    if (!key.startsWith("meal:") || value !is String) return null
    val stamp = key.substringAfter(':').toLongOrNull() ?: return null
    if (stamp < 0 || key != "meal:$stamp") return null
    // 只有旧审片版用顿号分份。新快照以换行起头，菜名里的顿号要原样保留。
    val lines = when {
        value.startsWith('\n') -> value.drop(1).split('\n')
        !integrated -> value.split('、')
        else -> return null
    }
    val pool = if (integrated) lines.first() else null
    val portions = if (integrated) lines.drop(1) else lines
    if (pool?.isDamaged() == true || portions.isEmpty()) return null

    // 截断的整餐不参与统计，不能把残存的几行当成全部份数。
    val counts = linkedMapOf<Pair<String, String>, Int>()
    for (line in portions) {
        val category = line.substringBefore(" · ")
        val name = line.substringAfter(" · ", "")
        if (category.isDamaged() || name.isDamaged()) return null
        val dish = category to name
        counts[dish] = (counts[dish] ?: 0) + 1
    }
    val dishes = counts.map { (dish, count) -> JournalDish(dish.first, dish.second, count) }
    val time = LocalDateTime.ofInstant(Instant.ofEpochMilli(stamp), zone)
    return JournalMeal(stamp, time, pool, dishes)
}

// 拒绝控制符、孤立的代理码元、换行及解码替换符，保留成对的 emoji 和连接符。
private val damagedCharacter = Regex("""[\p{Cc}\p{Cs}\u2028\u2029\uFFFD]""")
private fun String.isDamaged() = !hasVisibleName() || damagedCharacter.containsMatchIn(this)
