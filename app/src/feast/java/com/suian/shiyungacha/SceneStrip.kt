package com.suian.shiyungacha

import java.util.concurrent.Executor

/**
 * 帧号和背景一起交付，食器与帘沿按实际出屏图取样。只向前读，
 * 不积攒追不上的帧；解码持锁会拖住 UI，故只在进出队列时同步。
 */
internal class SceneStrip<T>(
    private val count: Int, private val worker: Executor, private val read: (Int) -> T,
    private val failed: (Exception) -> Unit
) {
    data class Snap<T>(val index: Int, val value: T)
    private val queue = ArrayDeque<Snap<T>>()
    private var current = Snap(0,read(0))
    private var wanted = 0
    private var queued = false
    private var closed = false

    @Synchronized fun request(index: Int): Snap<T> {
        if (closed) return current
        wanted = index.coerceIn(0, count - 1)
        while (queue.isNotEmpty() && queue.first().index <= wanted) current = queue.removeFirst()
        if (!queued && more()) {
            queued = true
            worker.execute(::fill)
        }
        return current
    }

    private fun tail() = queue.lastOrNull()?.index ?: current.index
    private fun more() = tail() < minOf(count - 1, wanted + 4)

    private fun fill() {
        while (true) {
            val index = synchronized(this) {
                if (closed || !more()) {
                    queued = false
                    return
                }
                maxOf(wanted,tail()+1)
            }
            val decoded = try {
                Snap(index,read(index))
            } catch (e: Exception) {
                synchronized(this) {
                    if (closed) return
                    close()
                }
                failed(e)
                return
            }
            synchronized(this) {
                if (closed) return
                if (index <= wanted) {
                    queue.clear()
                    current = decoded
                } else queue.addLast(decoded)
            }
        }
    }

    @Synchronized fun close() {
        closed = true
        queue.clear()
    }
}

/** 空景按真正绘制的帧号计数；屏幕刷新、解码预读和片尾停留都不能算新帧。 */
internal class SceneSamples(private val scene: FamilyScene) {
    private var last = -1
    private var requested = -1

    fun include(index: Int, target: Int = index): Boolean {
        requested = maxOf(requested, target)
        if (index <= last) return false
        last = index
        return true
    }

    fun frames(reason: String) = if (reason == "complete") scene.frames else requested + 1
}
