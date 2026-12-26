"""python -B test_witness.py；几何/解码实测需 KOTLINC、ANDROID_JAR 和 JDK。"""
import os
from io import StringIO
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


class Analysis(unittest.TestCase):
    def test_same_buffer_and_missing_samples(self):
        from witness import summarize
        result = summarize(StringIO("""requestNs,doneNs,status,frame,ui,preDrawNs
10,20,0,1,1,5
30,40,0,1,1,5
50,60,0,1,2,45
70,80,0,1,4,65
90,100,3,-1,-1,0
110,120,0,1,5,105
130,140,0,-1,6,125
150,160,0,3,7,145
170,180,0,5,8,165
"""))
        self.assertEqual(result["valid"], 7)
        self.assertEqual(result["read_again"], 1)
        self.assertEqual(result["adjacent_pairs"], 2)
        self.assertEqual(result["same_frame"], 1)
        self.assertEqual(result["same_across_gap"], 1)
        self.assertEqual(result["frame_jump_pairs"], 1)
        self.assertEqual(result["distinct_frames"], 3)

    def test_frozen_marker_and_impossible_timestamp(self):
        from witness import summarize
        result = summarize(StringIO("""requestNs,doneNs,status,frame,ui,preDrawNs
10000000,11000000,0,21,3,9000000
18000000,19000000,0,22,3,9000000
26000000,27000000,0,22,4,29000000
34000000,35000000,0,23,5,33000000
42000000,43000000,0,23,6,41000000
"""))
        self.assertEqual(result["conflicts"], 1)
        self.assertEqual(result["invalid_ui"], 1)
        self.assertEqual(result["adjacent_pairs"], 1)
        self.assertEqual(result["same_frame_preDraw_p50_ms"], 8)
        self.assertEqual(result["copy_p95_ms"], 1)


class Marker(unittest.TestCase):
    def test_android_codec(self):
        compiler = os.environ.get("KOTLINC") or shutil.which("kotlinc")
        sdk = os.environ.get("ANDROID_JAR")
        if not compiler or not sdk:
            self.skipTest("设置 KOTLINC 和 ANDROID_JAR 以直接验证 Android 端 Kotlin")
        source = Path(__file__).resolve().parents[3] / "app/src/animatic/java/com/suian/shiyungacha/FrameWitness.kt"
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp, "Check.kt")
            check.write_text(CHECK, encoding="utf-8")
            jar = str(Path(tmp, "check.jar"))
            subprocess.run([compiler, "-cp", sdk, str(source), str(check),
                            "-include-runtime", "-d", jar], check=True)
            subprocess.run(["java", "-cp", jar + os.pathsep + sdk,
                            "com.suian.shiyungacha.CheckKt"], check=True)


CHECK = """
package com.suian.shiyungacha

fun bind(window: android.view.Window, texture: android.view.TextureView, dir: java.io.File) {
    val witness = FrameWitness(window, texture, dir)
    witness.start(1)
    witness.stop()
}

fun main() {
    // 像素坐标（含窗口偏移），右、下开区间。
    check(WitnessStrip(720, 1600, 0, 0).box() == listOf(24, 12, 120, 28))
    check(WitnessStrip(1260, 2800, 11, 9).box() == listOf(53, 30, 221, 58))
    check(WitnessStrip(1080, 2400, 0, 80).box() == listOf(36, 98, 180, 122))

    val pixels = IntArray(96 * 16)
    fun row(y: Int, bits: String) {
        for (i in 0 until 96 * 8)
            pixels[96*y+i] = if (bits[i%96/4]=='1') -1 else 0xff000000.toInt()
    }
    row(0, "0101" + "1101010101" + "0010101010")
    row(8, "10" + "10000000001" + "01111111110")
    check(WitnessCode.frame(pixels) == 683)
    check(WitnessCode.ui(pixels) == 1025)
    check(WitnessCode.uiBits(1025) == "011111111101000000000101".toInt(2))
    for (id in 1..2047) {
        row(8, WitnessCode.uiBits(id).toString(2).padStart(24, '0').reversed())
        check(WitnessCode.ui(pixels) == id)
    }
    for (id in 0..683) {
        val bits = id.toString(2).padStart(10, '0').reversed()
        row(0, "0101" + bits + bits.map { if (it=='1') '0' else '1' }.joinToString(""))
        check(WitnessCode.frame(pixels) == id)
    }
    row(0, "0101" + "0000000000" + "0111111111") // 反码损坏
    check(WitnessCode.frame(pixels) == -1)
    row(0, "0101" + "0011010101" + "1100101010") // 684
    check(WitnessCode.frame(pixels) == -1)
    row(0, "0101" + "0000000000" + "1111111111")
    pixels[96*4+2] = 0xff888888.toInt()
    check(WitnessCode.frame(pixels) == -1)

    // 回读实际来自第 1 次窗口绘制，即使第 2 次已启动也不能冒认。
    val log = WitnessLog()
    check(log.mark(100L) == 1)
    check(log.mark(123L) == 2)
    log.record(130, 150, 0, 55, 1)
    log.record(160, 170, 3, -1, -1)
    check(log.csv().lines().take(3) == listOf(
        "requestNs,doneNs,status,frame,ui,preDrawNs",
        "130,150,0,55,1,100", "160,170,3,-1,-1,0"))
}
"""

if __name__ == "__main__":
    unittest.main()
