package com.suian.shiyungacha

/** 场景演出决定摄影和动作。家庭试演与历史流星分镜仍保留各自的入口。 */
internal enum class BreakfastShow {
    FAMILY, METEOR, MORNING;

    val board get() = this != FAMILY
}

/** 揭晓只选择摆盘和题字。id 兼容原来的 take 参数，不选择镜头、节拍或混音。 */
internal enum class DishReveal(val id:Int, val title:String, val ink:String?=null) {
    TEA_EGG(1,"茶叶蛋"),
    BUNS(2,"鲜肉包","triptych/title2.png"),
    CUSTARD(3,"水蒸蛋","triptych/title3.png")
}
