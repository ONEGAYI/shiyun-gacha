package com.suian.shiyungacha

/** 菜单里只有三种有效用途，选择一次就能同时设置两个存档字段。 */
internal enum class TagUse(val title: String, val enabled: Boolean, val draw: Boolean) {
    FIND("只用来找菜", true, false),
    DRAW("找菜和抽菜都能用", true, true),
    OFF("在本菜单停用", false, false),
}

internal val DishFacet.tagUse: TagUse get() = when {
    !enabled -> TagUse.OFF
    draw -> TagUse.DRAW
    else -> TagUse.FIND
}

/** 两种用途尽量用同一个例子。只用本菜单里仍存在的标签和现在的名字。 */
internal fun TagUse.hint(group: DishFacet): String {
    if (this == TagUse.OFF) return "选菜时隐藏这组，已打的标签会保留。"
    val tags = group.tags - UNGROUPED
    if (tags.isEmpty()) return if (this == TagUse.FIND) "添加标签后，就能给菜打标签、按标签筛选。"
        else "添加标签后，还能在「这餐怎么搭」里指定抽哪些菜。"
    fun short(id: String) = tags[id]?.takeIf { it.length <= 6 }
    val main = short("主食")
    val drink = short("饮品")
    val example = when (group.id) {
        PickerAxis.GROUP.id -> main
        PickerAxis.FLAVOR.id -> short("shiyun:tag/light")
        else -> null
    } ?: tags.values.firstOrNull { it.length <= 6 }
    if (this == TagUse.FIND) {
        val label = example?.let { "「$it」" }.orEmpty()
        return "给菜打上${label}标签，方便筛选。抽菜时不看这组标签。"
    }
    val action = when {
        group.id == PickerAxis.GROUP.id && main != null && drink != null -> {
            val unit = if (drink == "饮品") "杯" else "份"
            "选 1 份${main}和 1 $unit$drink"
        }
        group.name == "店铺" || group.name == "餐厅" -> "指定整餐都从同一家店抽"
        example != null -> "指定只抽标有「$example」的菜"
        else -> "指定只抽带某个标签的菜"
    }
    return "还能在「这餐怎么搭」里$action。"
}

internal fun RepeatRule.explanation() = when (this) {
    RepeatRule.ASK -> "菜够时不重复。不够时，先问你能否重复。"
    RepeatRule.FILL -> "尽量选不同的菜，缺几份就重复补几份。"
    RepeatRule.FREE -> "菜够时，也可能抽到两份相同的菜。"
    RepeatRule.NEVER -> "每份都不同。菜不够时要减份或加菜。"
}

internal fun Quality.explanation() = when (this) {
    Quality.AUTO -> "根据手机性能和发热情况自动调整画质。"
    Quality.SAVER -> "减少画面细节，降低耗电。"
    Quality.BALANCED -> "兼顾画面细节和流畅度，适合日常使用。"
    Quality.FINE -> "画面更细腻，对手机性能的要求也更高。"
}
