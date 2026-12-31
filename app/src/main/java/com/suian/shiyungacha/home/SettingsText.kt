package com.suian.shiyungacha

/** 示范沿用本菜单的标签名。预设已被改名、删掉或仅属于其他菜单时，不举失效的例子。 */
internal fun DishFacet.drawingHint(): String {
    if (!enabled) return "会同时开启标注和筛选。"
    if (tags.isEmpty()) return "先给这组添加标签，再用来搭配。"
    fun short(id: String) = tags[id]?.takeIf { it.length <= 6 }
    val main = short("主食")
    val drink = short("饮品")
    val drinkUnit = if (drink == "饮品") "杯" else "份"
    val light = short("shiyun:tag/light")
    return when {
        id == PickerAxis.GROUP.id && main != null && drink != null ->
            "在「这餐怎么搭」里指定份数，如 1 份${main}和 1 $drinkUnit$drink。"
        name == "店铺" || name == "餐厅" -> "在「这餐怎么搭」里，可限定整餐都来自同一家店。"
        id == PickerAxis.FLAVOR.id && light != null -> "在「这餐怎么搭」里，可指定只抽标有「$light」的菜。"
        else -> "在「这餐怎么搭」里，可用这组标签限定整餐或其中一份。"
    }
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
