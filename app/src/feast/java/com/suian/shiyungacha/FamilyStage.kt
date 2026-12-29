package com.suian.shiyungacha

import android.content.Context
import android.graphics.Canvas

/** 一次开席只加载所选一餐。相机、前景遮挡和食器同拍，跳时直接求目标姿态。 */
internal class FamilyStage(
    private val context: Context, val scene: FamilyScene, private val quality: Quality, val track: String?
) {
    val noon = if (scene == FamilyScene.NOON) NoonStage(context) else null
    private val dawn = if (scene == FamilyScene.SPARROW) SparrowStage(context, quality) else null
    private val paper = if (scene == FamilyScene.FOLD) PaperStage(context, quality) else null
    private val samples = SceneSamples(scene)
    private var meter: RunMeter? = null
    private var began = 0L
    private var firstMs: Long? = null

    fun start(width: Int, height: Int) {
        began = System.nanoTime()
        meter = RunMeter(context, System.currentTimeMillis(), quality, width, height, scene.fps).also {
            it.start()
        }
    }

    fun stop(reason: String) {
        val active = meter ?: return
        meter = null
        active.finishBackground(reason, firstMs, samples.frames(reason), scene.meal)
    }

    fun draw(c: Canvas, h: Float, elapsed: Float): FilmFrame? {
        if (elapsed >= 0f) stop("complete")
        if (elapsed >= 1670f) return null  // 已被入格后的漆面完全挡住
        val time = System.nanoTime()
        val index = scene.index(elapsed)
        val shot = when (scene) {
            FamilyScene.SPARROW -> checkNotNull(dawn).draw(c, h, index)
            FamilyScene.FOLD -> checkNotNull(paper).draw(c, h, index)
            FamilyScene.NOON -> {
                checkNotNull(noon).draw(c, h, elapsed)
                null
            }
        }
        meter?.let { active ->
            if (samples.include(shot?.index ?: index, index)) {
                val end = System.nanoTime()
                if (firstMs == null) firstMs = (end - began) / 1_000_000
                active.frame(time, true, end - time)
            }
        }
        return shot
    }

    fun release(reason: String) {
        stop(reason)
        dawn?.release()
        paper?.release()
    }
}
