package com.suian.shiyungacha

import java.io.DataInputStream
import java.io.InputStream
import java.nio.ByteBuffer

/** V30.4：盘底已随纸床移动，lift 只用来把影子留在纸上。开匣的前景按底片取样。 */
internal class FoldLens(data: ByteArray, cover: InputStream) {
    private val frames: Array<FoldFrame>

    init {
        val rail = Rail(data, 0, FamilyScene.FOLD.frames - 1, 10)
        val row = FloatArray(rail.stride)
        val paper = DataInputStream(cover)
        val pixels = ByteArray(FoldFrame.WIDTH * FoldFrame.HEIGHT)
        frames = Array(rail.count) { i ->
            rail.sample(i.toFloat(), row)
            val mask = if (i in 182..202) {
                paper.readFully(pixels)
                ByteBuffer.allocateDirect(pixels.size).apply { put(pixels); flip() }.asReadOnlyBuffer()
            } else null
            val pose = TrayPose(row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                row[7], row[8], row[9], 0f, sceneWeight = 1f)
            FoldFrame(i, pose, mask)
        }
        require(paper.read() == -1) { "晚餐遮挡帧数不符" }
    }

    fun at(index: Int): FoldFrame = frames[index.coerceIn(0, frames.lastIndex)]
}

internal class FoldFrame(
    override val index: Int, private val foot: TrayPose, val cover: ByteBuffer?
) : FilmFrame {
    companion object {
        const val WIDTH = 360
        const val HEIGHT = 640
    }

    override val visible get() = foot.opacity > 0f
    override fun pose(height: Float) = foot.copy(y = foot.y + (height - HEIGHT) * .5f, sceneHeight = height)
}
