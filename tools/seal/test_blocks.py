"""用记录式 Canvas 检查制版指令；无需设备。使用 kotlinc 或设置 KOTLIN_LIB 指向编译器所在 lib。"""
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
APP = HERE.parents[1] / "app/src/main/java/com/suian/shiyungacha"

GRAPHICS = """
package android.graphics

class Bitmap(val w:Int, val h:Int, val mutable:Boolean, val trace:MutableList<String>) {
    enum class Config { ARGB_8888 }
    var density = 160
    companion object {
        const val DENSITY_NONE = 0
        var count = 0
        fun createBitmap(w:Int,h:Int,config:Config):Bitmap {
            count++
            return Bitmap(w,h,true,mutableListOf())
        }
    }
    fun copy(config:Config,mutable:Boolean) = Bitmap(w,h,mutable,trace)
}
open class Shader { enum class TileMode { CLAMP } }
class LinearGradient(x:Float,y:Float,u:Float,v:Float,colors:IntArray,stops:FloatArray,mode:TileMode):Shader() {
    val spec = "$x,$y,$u,$v:$mode:" + colors.joinToString(","){it.toUInt().toString(16)} +
        ":" + stops.joinToString(",")
}
class Path(val data:String)
object PorterDuff { enum class Mode { DST_OUT } }
class PorterDuffXfermode(val mode:PorterDuff.Mode)
class Paint(flags:Int) {
    companion object { const val ANTI_ALIAS_FLAG = 1 }
    init { check(flags == ANTI_ALIAS_FLAG) }
    var color = 0xff000000.toInt()
    var alpha = 255
    var shader: Shader? = null
    var xfermode: PorterDuffXfermode? = null
}
class Canvas(val b:Bitmap) {
    private var grain = false
    private var cx = 0f
    private var cy = 0f
    private var angle = 0f
    fun save() { check(!grain); grain = true }
    fun restore() { check(grain); grain = false }
    fun rotate(degrees:Float) { angle = degrees }
    fun drawOval(l:Float,t:Float,r:Float,d:Float,p:Paint) {
        check(grain && l == -r && t == -d && p.xfermode?.mode == PorterDuff.Mode.DST_OUT)
        b.trace.add("eye ${cx.toDouble()} ${cy.toDouble()} $r $d $angle ${p.alpha}")
    }
    fun scale(x:Float,y:Float) { b.trace.add("scale $x $y") }
    fun translate(x:Float,y:Float) {
        if (grain) { cx = x; cy = y } else b.trace.add("translate $x $y")
    }
    fun drawPath(path:Path, p:Paint) {
        val ink = (p.shader as? LinearGradient)?.spec ?: p.color.toUInt().toString(16)
        val mode = p.xfermode?.mode?.name ?: "OVER"
        b.trace.add("$mode $ink " + path.data.splitToSequence(' ', '\\n').filter { it.isNotEmpty() }.joinToString(" "))
    }
}
"""

PARSER = """
package androidx.core.graphics
object PathParser {
    fun createPathFromPathData(data:String) = android.graphics.Path(data)
}
"""

PROBE = """
import android.graphics.Bitmap
import com.suian.shiyungacha.SealBlocks

fun main() {
    val blocks = SealBlocks
    check(Bitmap.count == 0)
    val all = listOf(blocks.swipe, blocks.star) + blocks.letters
    check(all[0] === blocks.swipe && all[1] === blocks.star && blocks.letters === blocks.letters)
    check(Bitmap.count == 5)
    all.forEach {
        check(!it.mutable && it.density == 0)
        println("plate ${it.w} ${it.h}")
        it.trace.forEach(::println)
    }
}
"""


def record(tmp):
    sources = APP
    inputs = [sources / "SealBlocks.kt", sources / "SealPaths.kt"]
    if not inputs[0].exists():
        raise AssertionError("缺少 SealBlocks.kt，无法制版")
    for name, code in {"Graphics": GRAPHICS, "Parser": PARSER, "Probe": PROBE}.items():
        path = tmp / (name + ".kt")
        path.write_text(code, encoding="utf-8")
        inputs.append(path)
    jar = tmp / "probe.jar"
    command = ["kotlinc", "-include-runtime"]
    runtime = [jar]
    if lib := os.getenv("KOTLIN_LIB"):
        runtime.extend(Path(lib).glob("kotlin-stdlib*.jar"))
        command = ["java", "-cp", Path(lib) / "*", "org.jetbrains.kotlin.cli.jvm.K2JVMCompiler",
                   "-no-stdlib", "-no-reflect", "-classpath", os.pathsep.join(map(str, runtime[1:]))]
    subprocess.run([*command, *(i for i in inputs if i.exists()), "-d", jar], check=True)
    output = subprocess.check_output(["java", "-cp", os.pathsep.join(map(str, runtime)), "ProbeKt"], text=True)
    return [p.splitlines() for p in output.split("plate ")[1:]]


class Blocks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            cls.blocks = record(Path(d))
        cls.ink = [[line for line in b[3:] if not line.startswith("eye ")] for b in cls.blocks]

    def test_plates(self):
        self.assertEqual([b[:3] for b in self.blocks], [
            ["1220 404", "scale 2.0 2.0", "translate -55.0 -95.0"],
            ["180 180", "scale 2.0 2.0", "translate 45.0 45.0"],
            ["440 430", "scale 2.0 2.0", "translate -85.0 -245.0"],
            ["350 430", "scale 2.0 2.0", "translate -270.0 -245.0"],
            ["460 430", "scale 2.0 2.0", "translate -411.0 -245.0"],
        ])

    def test_ink(self):
        red = "325.0,137.0,351.0,239.0:CLAMP:fffa6940,ffeb3a23,ffc61a13,ff931d1a:0.0,0.38,0.82,1.0"
        letters = ["OVER fffff7dc", "OVER fffff7dc", "DST_OUT aa000000"]
        self.assertEqual([[line.partition(" M")[0] for line in b] for b in self.ink], [
            ["OVER " + red, "OVER fff24a2e", "OVER 49ff8255", "DST_OUT ff000000", "OVER ffffc46b"],
            ["OVER ff971b16", "OVER fffff7dc", "OVER ffdb291b", "OVER ffffc46b"],
            letters, letters, letters,
        ])

    def test_all_contours_against_v17_3(self):
        original = HERE.parent / "constellations/seal.mjs"
        js = original.read_text(encoding="utf-8")
        paths = [" ".join(p.split()) for p in re.findall(r"[`'](M[^`']+)[`']", js.split("const stars")[0])]
        self.assertEqual(len(paths), 18)
        # 原稿先定义三字，最后在 carve() 中分别叠上三条划痕。
        for i in range(3):
            paths.insert(11 + i * 3, paths.pop(15 + i))
        self.assertEqual([line.split(" ", 2)[2] for b in self.ink for line in b], paths)

    def test_fixed_grain(self):
        # V17.3 grain() 继承最后一次 fillStyle；只有字版用了 #000a。
        for block, (seed, count, x, y, w, h, opacity) in zip(self.blocks, [
            (31, 7200, 76, 113, 556, 166, 255),
            (129, 130, -35, -33, 70, 66, 255),
            (85, 2100, 85, 260, 220, 190, 170),
            (270, 2100, 270, 260, 175, 190, 170),
            (411, 2100, 411, 260, 230, 190, 170),
        ], strict=True):
            def rand():
                nonlocal seed
                seed = seed * 16807 % 2147483647
                return seed / 2147483647

            eyes = [i for i, line in enumerate(block) if line.startswith("eye ")]
            self.assertEqual(len(eyes), count)
            # 朱笔的金泥盖在砂眼上，其他四版最后才打砂眼。
            self.assertEqual(eyes[-1], len(block) - (2 if seed == 31 else 1))
            for i in eyes:
                r = .2 + rand() ** 6 * 1.2
                alpha = round((.25 + rand() * .7) * opacity)
                expected = [x + rand()*w, y + rand()*h, r, r*(.25 + rand()), -14.32394488, alpha]
                for a, b in zip(map(float, block[i].split()[1:]), expected, strict=True):
                    self.assertAlmostEqual(a, b, delta=.00004)


if __name__ == "__main__":
    unittest.main()
