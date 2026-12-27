package com.suian.shiyungacha

import android.content.Context
import android.media.AudioAttributes
import android.media.SoundPool
import android.os.SystemClock
import android.util.Log

/** 从当前工程拟音中切出的一声起盘和一声落桌；全餐共用，不按菜品切换音乐。 */
internal class TableSounds(context: Context) {
    private val player=SoundPool.Builder()
        .setMaxStreams(3)
        .setAudioAttributes(AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).build()
    private val samples=listOf("lift","set").associateWith { name ->
        context.assets.openFd("feast/$name.wav").use { player.load(it,1) }
    }

    fun play(name: String, x: Float) {
        val level=if(name=="lift") .88f else .72f
        val pan=(x-180f)/360f
        val left=level*(1f-pan.coerceAtLeast(0f))
        val right=level*(1f+pan.coerceAtMost(0f))
        val stream=player.play(samples.getValue(name),left,right,1,0,1f)
        if(stream!=0) Log.i("Feast19","cue $name ${SystemClock.uptimeMillis()} $left $right")
    }

    fun pause() = player.autoPause()
    fun resume() = player.autoResume()
    fun release()=player.release()
}
