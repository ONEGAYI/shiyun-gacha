package com.suian.shiyungacha

/** 滑到桌面边缘时让热区向内收，保留可见文字的点击，不侵入底部确认栏。 */
internal fun swapCenter(y: Float, top: Float, bottom: Float, radius: Float = 21f): Float =
    y.coerceIn(top + radius, maxOf(top + radius, bottom - radius))

internal enum class DeskBack { EXIT, SKIP, HOME, DISCARD_PROMPT, RECEIPT }

/** 同一位置换了按钮时拦截连点；另一侧的撤销和同一按钮连续加份不受影响。 */
internal class DeskTap(private val title: String, val x: Float, val y: Float, val at: Long) {
    fun blocks(next: String, nextX: Float, nextY: Float, now: Long) =
        next != title && now - at < 300L &&
            kotlin.math.abs(nextX - x) < 28f && kotlin.math.abs(nextY - y) < 28f
}

internal enum class WallMode { LOCKED, PENDING, CONFIRMED }

internal class WallLine(val seat: OrderSeat, val canSwap: Boolean, val canChangeVariant: Boolean) {
    val price = when (val amount = seat.priceFen) {
        null -> "未标价"
        0L -> "免费"
        else -> formatFen(amount)
    }
    val detail = listOfNotNull(seat.variantLabel, price).joinToString("，")
}

internal fun FeastSession.receiptDescription(index: Int): String {
    val line = lines[index]
    val seat = line.seat
    val base = "已定，第${index + 1}份，${seat.category}，${seat.name}"
    return if (seat.variantLabel == null && seat.priceFen == null) base else "$base，${line.detail}"
}

/** 操作只看引擎已经落盘的记录和当前镜头，不再单独维护“已定”标志。 */
internal fun wallMode(page: Page, swapIndex: Int, receipt: Long?) = when {
    page != Page.WALL || swapIndex >= 0 -> WallMode.LOCKED
    receipt != null -> WallMode.CONFIRMED
    else -> WallMode.PENDING
}

internal enum class Page {
    HOME, WAIT, OPEN, WALL, MENU, BOOK, ERROR;

    fun visible(failed: Boolean) = if (failed) ERROR else this
    val exitsOnBack get() = this == HOME || this == ERROR

    fun back(family: Boolean): DeskBack = when {
        exitsOnBack -> DeskBack.EXIT
        this == WAIT || this == OPEN -> DeskBack.SKIP
        this == WALL -> if (family) DeskBack.EXIT else DeskBack.DISCARD_PROMPT
        this == BOOK && family -> DeskBack.RECEIPT
        else -> DeskBack.HOME
    }

    companion object {
        fun start(reveal: Boolean, hasWall: Boolean) = when {
            reveal -> WAIT
            hasWall -> WALL
            else -> HOME
        }
    }
}
