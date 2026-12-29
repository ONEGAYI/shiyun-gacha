package com.suian.shiyungacha

import kotlin.math.ceil

internal data class TrayGLFrame(
    val items: List<TrayItem>, val viewHeight: Float, val clipTop: Float, val clipBottom: Float,
    val film: FilmFrame? = null
) {
    fun glBottom(h: Int) = h - (clipBottom * h / viewHeight).toInt().coerceIn(0, h)
    fun glHeight(h: Int): Int {
        val top = ceil(clipTop * h / viewHeight).toInt().coerceIn(0, h)
        return (h - top - glBottom(h)).coerceAtLeast(0)
    }

    /** 下摆由画幅坐标转到 GL 窗口像素。中心不动，Y 翻向，余幅不参与缩放。 */
    fun glHem(width: Int, height: Int, out: FloatArray) {
        val gust = film as? GustFrame
        if (gust == null || gust.index >= 238) {
            out.fill(0f)
            return
        }
        val scale = 640f * height / viewHeight
        out[0] = 1f / width
        out[1] = height * .5f + (.5f - gust.mid) * scale
        out[2] = -gust.slope * scale
        out[3] = -gust.bend * scale
    }

    val paper get() = (film as? FoldFrame)?.cover

    /** 纸翼遮罩与居中底片同幅，GL 片元 (x,y) 对应 (x*a, c-y*b)。 */
    fun glPaper(width: Int, height: Int, out: FloatArray) {
        if (paper == null) {
            out.fill(0f)
            return
        }
        val scale = viewHeight / FoldFrame.HEIGHT
        out[0] = 1f / width
        out[1] = scale / height
        out[2] = .5f + .5f * scale
    }
}

/** UI 线程：揭帘或开匣期间先等画布提交，再把同一张底片的食器交给独立 Surface。 */
internal class CurtainGate(private val publish: (TrayGLFrame) -> Unit) {
    private class Commit : Runnable {
        var ready: Runnable? = null
        override fun run() { ready?.run() }
    }

    private var next: Commit? = null
    private var issued = 0L
    private var published = 0L
    var watching = false
        private set

    // ViewRoot 在 onDraw 之前收集回调。预注册时还不知道这次实际画到哪一张。
    fun beforeDraw(): Runnable = Commit().also { next = it }

    /** 返回非空时由调用方补约回调（刚进遮挡段，或系统不支持预注册）。 */
    fun submit(frame: TrayGLFrame): Runnable? {
        val commit = next
        next = null
        val id = ++issued
        watching = frame.paper != null || (frame.film is GustFrame && frame.film.index < 238)
        if (!watching) {
            published = id
            publish(frame)
            return null
        }
        val ready = Runnable {
            if (id > published) {
                published = id
                publish(frame)
            }
        }
        if (commit == null) return ready
        commit.ready = ready
        return null
    }
}

/** 一个待处理的唤醒，帧被更新而不排队。消费之后保留快照，供尺寸改变或重接时重画。 */
internal class TrayGLFrames {
    @Volatile var latest = TrayGLFrame(emptyList(), 1f, 0f, 1f)
        private set
    private var pending = false

    @Synchronized fun offer(frame: TrayGLFrame): Boolean {
        if (latest == frame) return false
        latest = frame
        if (pending) return false
        pending = true
        return true
    }

    @Synchronized fun take(): TrayGLFrame {
        pending = false
        return latest
    }

    // 同一段运动允许刚画完的帧出屏。切换空层或跳过特写后，不能再把旧帘边、纸翼盖上去。
    fun mayPresent(frame: TrayGLFrame): Boolean {
        val next = latest
        return frame.items.isEmpty() == next.items.isEmpty() && (frame.film == null) == (next.film == null)
    }
}
