package com.suian.shiyungacha

import android.content.Context
import android.os.Build
import android.os.Debug
import android.os.PowerManager
import java.io.File
import java.nio.file.Files
import java.nio.file.StandardCopyOption.ATOMIC_MOVE
import java.util.concurrent.Executors

/** 一次开席演出对应一个实例。由同一线程依次 start、frame、finish。 */
class RunMeter(
    context: Context,
    private val drawId: Long,
    private val quality: Quality,
    private val width: Int,
    private val height: Int,
    targetFps: Int,
) {
    private val app = context.applicationContext
    private val window = FrameWindow(targetFps)
    private var updates: TextureUpdates? = null
    private var startedNs = 0L
    internal var intervalP95Ns: Long? = null
        private set

    internal fun attachUpdates(updates: TextureUpdates) {
        this.updates = updates
    }

    fun start() {
        startedNs = System.nanoTime()
    }

    fun frame(frameTimeNs: Long, submitted: Boolean, cpuNs: Long) {
        window.frame(frameTimeNs, submitted, cpuNs)
    }

    /** firstUpdateMs 从进入演出组件算到首次纹理更新回调，独立于 start 的计时。 */
    fun finish(reason: String, firstUpdateMs: Long? = null): String =
        save(reason, firstUpdateMs, null)

    internal fun finishBackground(reason: String, firstDrawMs: Long?, frames: Int, meal: Meal = Meal.BREAKFAST) {
        save(reason, firstDrawMs, frames, meal)
    }

    private fun save(reason: String, firstUpdateMs: Long?, frames: Int?, meal: Meal = Meal.BREAKFAST): String {
        val elapsed = (System.nanoTime() - startedNs) / 1_000_000
        val stats = window.stats(firstUpdateMs, updates?.stats())
        intervalP95Ns = stats.intervalP95Ns
        io.execute {
            val heat = runCatching {
                if (Build.VERSION.SDK_INT >= 29) {
                    app.getSystemService(PowerManager::class.java)?.currentThermalStatus
                } else null
            }.getOrNull()
            val pss = runCatching {
                Debug.MemoryInfo().apply { Debug.getMemoryInfo(this) }.totalPss
            }.getOrNull()
            val record = stats.record(drawId, quality, width, height, reason, elapsed, pss, heat, frames, meal)
            writeFailed = runCatching { history(app).append(record) }.isFailure
        }
        return stats.compact()
    }

    companion object {
        // 串行化读写：演出结束立即打开记录时，也能看到刚入队的那轮。
        private val io = Executors.newSingleThreadExecutor()
        private var writeFailed = false

        private fun history(context: Context) = RunHistory(File(context.noBackupFilesDir, "run-meter.txt"))

        /** 仅在 IO 线程调用。 */
        fun report(context: Context): String = io.submit<String> {
            runCatching { history(context).report(writeFailed) }
                .getOrElse { "暂时无法读取本机记录，请稍后重试。" }
        }.get()
    }
}

/** 仅由 RunMeter 的串行队列访问；同目录原子替换，外部只读回完整报告。 */
internal class RunHistory(private val file: File) {
    fun read(): String = if (file.exists()) file.readText() else ""

    fun report(writeFailed: Boolean): String = buildString {
        val records = read()
        if (writeFailed) append("最近一次记录未能保存，请检查存储空间。\n\n")
        if (records.isEmpty()) {
            append("暂无记录。选好一餐，点「今天吃什么」看一次演出。")
        } else {
            append("提交和纹理更新不代表实际显示。\n\n")
            append(records)
            val hasBackground = "空景绘制" in records
            if (hasBackground) append("\n\n三餐只统计从开演到交盘的空景。绘制数按不同帧号计，分母为本段应有的帧数。首画等待从开演算到首次绘制空景；间隔不含同帧重复绘制，不代表屏幕帧率。")
            if (!hasBackground || "纹理更新" in records) {
                append("\n\n首画等待从进入演出组件算到首次纹理更新回调，不等于物理上屏时间。更新间隔取相邻两次回调到达界面线程的时间差。")
                append("\n\n提交为成功数 / 尝试数。提交间隔取相邻成功提交对应的帧时间戳之差；CPU 侧统计每次尝试的耗时。P95 表示至少 95% 的样本不超过该值。")
                append("\n\n漏拍按首末尝试之间的目标节拍估算，含未提交次数。")
            }
            append("\n\nPSS 为进程分摊内存，热状态为系统报告的热限制等级，均在结束后采一次。")
        }
    }

    fun append(record: String) {
        val recent = read().split("\n\n").filter { it.isNotEmpty() }.take(9)
        val pending = file.resolveSibling(file.name + ".tmp")
        pending.writeText((listOf(record) + recent).joinToString("\n\n"))
        Files.move(pending.toPath(), file.toPath(), ATOMIC_MOVE)
    }
}
