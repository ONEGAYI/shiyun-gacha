package com.suian.shiyungacha

/** 历史格式的固定字典，不随当前菜品库增删、改名或重排。 */
internal object LegacyFoods {
    // 只有 menu.v1 及同期的待选快照按菜名识别，顺序用于核对出厂清单。
    val menuV1 = listOf(
        Food("shaomai","糯米烧卖"),
        Food("huajuan","葱香花卷"),
        Food("har_gow","水晶虾饺"),
        Food("lava_bun","奶黄流沙包"),
        Food("soy_cruller","豆浆油条"),
        Food("scallion_pie","葱油饼"),
        Food("jianbing","煎饼果子"),
        Food("roujiamo","肉夹馍"),
        Food("hot_noodles","热干面"),
        Food("wontons","鲜肉小馄饨"),
        Food("congee","皮蛋瘦肉粥"),
        Food("hulatang","胡辣汤"),
        Food("rice_roll","粢饭团"),
        Food("sandwich","鸡蛋三明治"),
        Food("corn_yam","玉米红薯"),
        Food("yogurt","鲜果燕麦酸奶杯"),
        Food("buns","鲜肉包"),
        Food("custard","水蒸蛋"),
        Food("tea_egg","茶叶蛋"),
        Food("soy_milk","豆浆")
    )

    // family.menu.3、开席存档和菜单 ZIP v1 都有显式模型键。没有键的手写菜不查名称。
    val menuZipV1 = menuV1 + Food("braise", "红烧肉饭")
    private val ids = menuZipV1.associate { food ->
        food.key to if (food.key == "tea_egg") "shiyun:food/egg" else "shiyun:food/${food.key}"
    }

    fun foodId(model: String?): String? = ids[model]

    // 只分配菜单本地编号，不决定是否有这道菜、它叫什么或从哪里读模型。
    private val localIds = ids.entries.associate { it.value to it.key }
    fun defaultLocalId(foodId: String) = localIds[foodId] ?: "p:$foodId"
}
