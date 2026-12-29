package com.suian.shiyungacha

import java.io.DataInputStream
import java.io.InputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder

/** V30.4：盘底已随纸床移动，lift 只把影子留在纸上。画纸与 GL 遮挡共用同一份投影。 */
internal class FoldLens(data: ByteArray, hinges: InputStream) {
    private val frames: Array<FoldFrame>

    init {
        val rail = Rail(data, 0, FamilyScene.FOLD.frames - 1, 10)
        val row = FloatArray(rail.stride)
        val paper = DataInputStream(hinges)
        val bytes = ByteArray(130 * 4)
        val floats = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN).asFloatBuffer()
        val cover = PaperCover()
        frames = Array(rail.count) { i ->
            rail.sample(i.toFloat(), row)
            paper.readFully(bytes)
            floats.rewind()
            val sheet = PaperSheet(FloatArray(130).also { floats.get(it) })
            val pose = TrayPose(row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                row[7], row[8], row[9], 0f, sceneWeight = 1f)
            FoldFrame(i, pose, sheet, cover.build(i, sheet))
        }
        require(paper.read() == -1) { "折页投影帧数不符" }
    }

    fun at(index: Int): FoldFrame = frames[index.coerceIn(0, frames.lastIndex)]
}

internal class FoldFrame(
    override val index: Int, private val foot: TrayPose, val sheet: PaperSheet, val cover: ByteBuffer?
) : FilmFrame {
    companion object {
        const val WIDTH = 360
        const val HEIGHT = 640
    }

    override val visible get() = foot.opacity > 0f
    override fun pose(height: Float) = foot.copy(y = foot.y + (height - HEIGHT) * .5f, sceneHeight = height)
}
