package com.suian.shiyungacha

/** 按实际绘制的时间采样计数；屏幕刷新和片尾停留不能重复计数。 */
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
