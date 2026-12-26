package com.suian.shiyungacha

/** 序号只选择内置片目，不把 Intent 内容当成本机路径。0 是原有分镜包。 */
internal enum class BoardChoice(val id:Int,val title:String,val dish:String) {
    CLASSIC(0,"偷看一眼","茶叶蛋"),
    OFFER(1,"第一筷，给你","茶叶蛋"),
    SNACK(2,"神筷偷嘴","鲜肉包"),
    MINCE(3,"揭盖见鲜","水蒸蛋");

    val label get()=when(this) {
        CLASSIC -> dish
        OFFER -> "18.2  $dish"
        SNACK, MINCE -> "16.$id  $dish"
    }

    val sheet get()=if(id==0) "animatic/timing.csv" else "triptych/take$id.csv"
    val sound get()=if(id==0) null else "triptych/t$id.ogg"

    companion object {
        fun select(triptych:Boolean,id:Int) = when {
            !triptych -> CLASSIC
            id==SNACK.id -> SNACK
            id==MINCE.id -> MINCE
            else -> OFFER
        }
    }
}
