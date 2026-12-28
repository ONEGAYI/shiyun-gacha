package com.suian.shiyungacha

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import kotlin.concurrent.thread

class RunMeterTest {
    @get:Rule val temp = TemporaryFolder()

    @Test fun rejectionAndMissingCallbacksAreCountedOnce() {
        val window = FrameWindow(60)
        window.frame(0, true, 1_000_000)
        window.frame(16_666_667, false, 9_000_000)
        window.frame(50_000_000, true, 2_000_000)
        window.frame(66_666_667, false, 1_000_000)
        val stats = window.stats()
        assertEquals(4, stats.attempts)
        assertEquals(2, stats.submitted)
        assertEquals(3L, stats.missed)
        assertEquals(50_000_000L, stats.intervalP95Ns)
        assertEquals(9_000_000L, stats.cpuP95Ns)
    }

    @Test fun jitterAtNinetyHzDoesNotInventMissedSixtyHzBeats() {
        val window = FrameWindow(60)
        for (i in 0..120) {
            val pulse = (3L * i + 1) / 2
            window.frame(pulse * 1_000_000_000 / 90, true, 0)
        }
        assertEquals(0L, window.stats().missed)
    }

    @Test fun nearestRankP95AndWorstGapAreDistinct() {
        val window = FrameWindow(30)
        var timestamp = 0L
        window.frame(timestamp, true, 0)
        for (i in 1..20) {
            timestamp += i * 1_000_000L
            window.frame(timestamp, true, i * 1_000_000L)
        }
        assertEquals(19_000_000L, window.stats().intervalP95Ns)
        assertEquals(20_000_000L, window.stats().intervalMaxNs)
    }

    @Test fun skippingDoesNotAssumeAFullTakeOrReportZeroLatency() {
        val window = FrameWindow(30)
        assertNull(window.stats().missed)
        assertNull(window.stats().cpuP95Ns)
        window.frame(100, false, 1)
        window.frame(33_333_433, true, 1)
        assertEquals(1L, window.stats().missed)
        assertNull(window.stats().intervalP95Ns)
    }

    @Test fun reportLabelsUnknownSamplesAndDoesNotStoreFreeText() {
        val stats = FrameWindow(30).stats()
        val text = stats.record(123, Quality.SAVER, 720, 1600, "菜名\n\n异常", 240, null, null)
        assertFalse(text.contains("菜名"))
        assertTrue(text.contains("省电"))
        assertTrue(text.contains("720×1600"))
        assertTrue(text.contains("PSS 未知"))
        assertTrue(text.contains("热状态 未知"))
        val sample = stats.record(124, Quality.FINE, 720, 1600, "skip", 42, 1536, 2)
        assertTrue(sample.contains("跳过"))
        assertTrue(sample.contains("PSS 1.5 MiB"))
        assertTrue(sample.contains("热状态 中度"))
    }

    @Test fun firstUpdateIsIndependentOfSubmissionTimesAndMissingIsNotZero() {
        val window = FrameWindow(60)
        window.frame(1_000_000, true, 2_000_000)
        window.frame(17_666_667, true, 2_000_000)
        for ((sample, expected) in listOf(
            184L to "184 ms", 0L to "0 ms", null to "未采到", -1L to "未采到",
        )) {
            val stats = window.stats(firstUpdateMs = sample)
            val record = stats.record(7, Quality.FINE, 720, 1600, "complete", 2100, null, null)
            assertTrue(record.lines().contains("首画等待 $expected"))
            assertTrue(stats.compact().contains("首画等待 $expected"))
            assertEquals(16_666_667L, stats.intervalP95Ns)
        }
        assertTrue(window.stats().compact().contains("首画等待 未采到"))
    }

    @Test fun textureUpdatesMeasureArrivalGapsIndependentlyOfSubmissions() {
        val window = FrameWindow(60)
        window.frame(0, true, 1000)
        window.frame(16_666_667, true, 1000)
        val updates = TextureUpdates()
        var timestamp = 0L
        updates.record(timestamp)
        for (i in 20 downTo 1) {
            timestamp += i * 1_000_000L
            updates.record(timestamp)
        }
        val stats = window.stats(84, updates.stats())
        updates.record(timestamp + 500_000_000L)
        val text = stats.record(11, Quality.FINE, 720, 1600, "complete", 2100, null, null)
        assertEquals("#11 · 精致 · 播完 · 2100 ms", text.lineSequence().first())
        assertTrue(text.contains("纹理更新 21 次"))
        assertTrue(text.contains("更新间隔 P95 19.0 ms · 最长 20.0 ms"))
        assertTrue(text.contains("提交间隔 P95 16.7 ms · 最长 16.7 ms"))
        assertTrue(stats.compact().contains("提交间隔 P95 16.7 ms"))
        assertEquals(16_666_667L, stats.intervalP95Ns)
    }

    @Test fun unavailableCounterAndZeroOrOneUpdateNeverInventAnInterval() {
        val window = FrameWindow(60)
        val updates = TextureUpdates()
        fun record(counter: TextureUpdates?) = window.stats(updates = counter?.stats())
            .record(2, Quality.SAVER, 720, 1600, "skip", 10, null, null)
        assertTrue(record(null).contains("纹理更新 未知"))
        assertTrue(record(updates).contains("纹理更新 0 次"))
        updates.record(43L)
        assertTrue(record(updates).contains("纹理更新 1 次"))
        assertTrue(record(updates).contains("更新间隔 P95 未知 · 最长 未知"))
    }

    @Test fun snapshotsRemainConsistentAcrossThreadsAndBufferBoundaries() {
        val updates = TextureUpdates()
        val producer = thread { repeat(1000) { updates.record(it * 8_000_000L) } }
        repeat(10) {
            val snapshot = updates.stats()
            if (snapshot.count >= 2) {
                assertEquals(8_000_000L, snapshot.intervalP95Ns)
                assertEquals(8_000_000L, snapshot.intervalMaxNs)
            }
        }
        producer.join()
        val final = updates.stats()
        assertEquals(1000, final.count)
        assertEquals(8_000_000L, final.intervalP95Ns)
        assertEquals(8_000_000L, final.intervalMaxNs)
    }

    @Test fun reportShowsTheLatestRunAndExplainsWhatWasMeasured() {
        val history = RunHistory(temp.root.resolve("run-meter.txt"))
        assertTrue(history.report(false).contains("今天吃什么"))
        history.append("第 1 轮")
        history.append("第 2 轮")
        val report = history.report(false)
        assertEquals("提交和纹理更新不代表实际显示。", report.substringBefore("\n\n"))
        assertTrue(report.substringAfter("第 1 轮").contains("不等于物理上屏"))
        assertTrue(report.contains("第 2 轮\n\n第 1 轮"))
        assertTrue(history.report(true).contains("未能保存"))
    }

    @Test fun familyScenesIdentifyTheCorrectMealAndKeepOldRecordsReadable() {
        val history = RunHistory(temp.root.resolve("run-meter.txt"))
        val stats = FrameWindow(30).stats()
        fun run(meal: Meal) = stats.record(2, Quality.SAVER, 360, 640, "complete", 10000,
            null, null, backgroundFrames = 300, meal = meal)
        for ((meal, label) in listOf(Meal.BREAKFAST to "早雀打滑", Meal.LUNCH to "一匙载舟",
                Meal.DINNER to "折夜成席")) {
            assertTrue(run(meal).contains(label))
            assertTrue(run(meal).contains(meal.title))
        }
        history.append(run(Meal.DINNER))
        val one = history.report(false)
        assertTrue(one.contains("空景绘制"))
        assertFalse(one.contains("早雀"))
        assertFalse(one.contains("纹理更新回调"))
        history.append("#1 · 早雀 · 省电\n首画等待 9 ms · 空景绘制 275/300")
        history.append(stats.record(3, Quality.SAVER, 360, 800, "skip", 260, null, null))
        val mixed = history.report(false)
        assertTrue(mixed.contains("空景绘制 275/300"))
        assertTrue(mixed.contains("折夜成席"))
        assertTrue(mixed.contains("纹理更新回调"))
    }

    @Test fun historySurvivesReopenAndKeepsTenMostRecentFirst() {
        val file = temp.root.resolve("run-meter.txt")
        val history = RunHistory(file)
        assertTrue(history.read().isEmpty())
        for (i in 1..12) history.append("第 ${i} 轮\n第二行")
        val text = RunHistory(file).read()
        assertEquals((12 downTo 3).joinToString("\n\n") { "第 ${it} 轮\n第二行" }, text)
    }
}
