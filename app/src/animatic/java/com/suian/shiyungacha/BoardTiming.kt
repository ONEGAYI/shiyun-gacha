package com.suian.shiyungacha

/** 左列是实际放映帧；中列是美术曲线与材质的坐标，并非旧版播放时间。 */
internal class BoardTiming(csv: String, val scene:BoardChoice=BoardChoice.CLASSIC) {
    companion object { const val FPS = 60 }

    private data class Cue(val frame: Int, val n: Float, val name: String)
    private val cues = csv.trim().lines().drop(1).filter(String::isNotBlank).map { row ->
        val (f,n,name) = row.split(',')
        Cue(f.toInt(),n.toFloat(),name)
    }
    init {
        require(cues.size >= 2 && (cues.first() == Cue(0,0f,"table") || cues.first() == Cue(0,22f,"sky")))
        require(cues.all { it.n.isFinite() } && cues.distinctBy { it.name }.size == cues.size)
        require(cues.zipWithNext().all { (a,b) -> b.frame > a.frame && b.n > a.n })
    }

    val last = cues.last().frame
    val durationMs = (last+1)*1000/FPS
    fun frame(name:String) = cues.first { it.name == name }.frame

    fun source(f:Float):Float {
        if (f<=0f) return cues.first().n
        for (i in 1..cues.lastIndex) {
            val end = cues[i]
            if (f<=end.frame) {
                val start = cues[i-1]
                return start.n + (end.n-start.n) * ((f-start.frame)/(end.frame-start.frame))
            }
        }
        return cues.last().n
    }

    // 晨光版的朱砂题签取放映帧，和菜名无关；V15 仍按美术时钟取样。
    fun sealFrame(frame:Int): Int? = frame.takeUnless { scene==BoardChoice.CLASSIC }

    fun advance(start:Int,elapsedNs:Long):Int {
        val delta = elapsedNs.coerceIn(0L,durationMs*1_000_000L)*FPS/1_000_000_000L
        return (start+delta.toInt()).coerceIn(0,last)
    }

    /** 只允许本包内离线取帧；不接受文件名或任意目录。 */
    fun selection(request:String):List<Int> {
        if (request=="all") return (0..last).toList()
        val frames = request.split(',').map { it.toInt() }
        require(frames.all { it in 0..last } && frames.zipWithNext().all { (a,b) -> b>a })
        return frames
    }
}
