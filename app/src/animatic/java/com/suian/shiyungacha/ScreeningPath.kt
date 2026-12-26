package com.suian.shiyungacha

/** BASE 复现 V16 的纹理 + 到达时间；PACE 只换选格；DIRECT 把整幅片面交给系统独立合成。 */
internal enum class PathMode {
    BASE, PACE, DIRECT, LOCKED;

    val independent get() = this==DIRECT || this==LOCKED
    fun useSurface(scene: BoardChoice, proof: Boolean) = independent && scene==BoardChoice.MORNING && !proof
    fun surfaceFps(scene: BoardChoice, proof: Boolean, api: Int): Int? =
        if (this==LOCKED && useSurface(scene,proof) && api>=31) BoardTiming.FPS else null
}

/** 只接受本试映包私有目录中的一次性请求。数字和模式不是 Intent 参数。 */
internal data class ScreeningRequest(val count: Int, val mode: PathMode, val witness: Boolean) {
    companion object {
        fun parse(line: String): ScreeningRequest? {
            val fields=line.trim().split(' ')
            if (fields.size != 3) return null
            val count=fields[0].toIntOrNull()?.takeIf { it in 1..5 } ?: return null
            val mode=PathMode.entries.find { it.name.lowercase() == fields[1] } ?: return null
            // SurfaceView 的片面不属于应用窗口，不能把背景层当作目击帧。
            val witness=when (fields[2]) {
                "witness" -> if (mode.independent) return null else true
                "plain" -> false
                else -> return null
            }
            return ScreeningRequest(count, mode, witness)
        }
    }
}
