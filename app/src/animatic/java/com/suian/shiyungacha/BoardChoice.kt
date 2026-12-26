package com.suian.shiyungacha

/** 由审片包选定场景。换菜时保留同一个场景和放映时钟。 */
internal enum class BoardChoice(
    val show:BreakfastShow, val title:String, val sheet:String, val sound:String?,
    val dishes:List<DishReveal>,
) {
    CLASSIC(BreakfastShow.METEOR,"分镜 15","animatic/timing.csv",null,listOf(DishReveal.TEA_EGG)),
    MORNING(BreakfastShow.MORNING,"第一筷，给你","triptych/take1.csv","triptych/t1.ogg",DishReveal.entries);

    fun select(id:Int) = dishes.firstOrNull { it.id==id } ?: dishes.first()
    fun label(dish:DishReveal) = if (this==MORNING) "晨光  ${dish.title}" else dish.title
}