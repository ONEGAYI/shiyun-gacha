"""在母带和实际放映表上跑 CLI，检查观众听见的 Ogg 解码结果。"""
from array import array
import csv
import os
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("TRIPTYCH_ROOT", HERE.parents[1]))
TIMINGS = Path(os.environ.get("TRIPTYCH_TIMINGS", HERE))


class TestPremix(unittest.TestCase):
    def test_screening_tracks(self):
        with TemporaryDirectory() as out:
            subprocess.run([sys.executable, "-B", HERE / "mix.py", "--root", ROOT,
                            "--timings", TIMINGS, "--out", out], check=True)
            for take in (1, 2, 3):
                with self.subTest(take=take):
                    self.check_track(Path(out) / f"t{take}.ogg", take)

    def check_track(self, path, take):
        with (TIMINGS / f"take{take}.csv").open(encoding="utf-8-sig") as f:
            at = {row["beat"]: int(row["frame"]) for row in csv.DictReader(f)}
        # 不给解码器指定 -ar/-ac，避免重采样或补声道掩盖交付规格错误。
        with path.open("rb") as f:
            header = f.read(80)
        self.assertTrue(header.startswith(b"OggS"))
        self.assertEqual(struct.unpack_from("<BI", header, header.index(b"\x01vorbis") + 11),
                         (2, 48000))
        pcm = array("f", subprocess.check_output([os.environ.get("FFMPEG", "ffmpeg"),
                    "-v", "error", "-nostdin", "-i", path, "-f", "f32le", "-"]))
        self.assertEqual(len(pcm), (at["end"] + 1) * 800 * 2)

        def peak(a, b):
            return max(map(abs, pcm[round(a * 1600):round(b * 1600)]))

        self.assertLess(peak(0, at["end"] + 1), .98)
        for beat in ("click", "handle", "glass", "pull", "hook", "land"):
            self.assertGreater(peak(at[beat] - 1, at[beat] + 2), .10, beat)
        self.assertGreater(peak(at["glass"] - 1, at["glass"] + 2), .52)
        self.assertLess(peak(at["glass"] + 13, at["holdGlass"]), .002)
        self.assertLess(peak(at["pull"] + 9, at["hook"] - 9), .003)
        self.assertLess(peak(at["end"] - 5, at["end"] + 1), .001)
        for i in range(5):
            star = at["stars"] + i * (at["title"] - at["stars"]) / 5
            self.assertGreater(peak(star - 1, star + 2), .10, f"star {i + 1}")
        if take == 1:
            # 落筷惊走笼盖。
            self.assertGreater(peak(at["pounce"] - 1, at["pounce"] + 3), .19)
        elif take == 2:
            # 掩体、人赃俱获：两次定格；顶飞和夹空分开听。
            self.assertLess(peak(at["peekEdge"] + 2, at["watch"] - 2), .001)
            self.assertLess(peak(at["lean"] + 1, at["pounce"] - 2), .001)
            for beat in ("pounce", "flinch"):
                self.assertGreater(peak(at[beat] - 1, at[beat] + 2), .21)
        else:
            # 葱落之前屏息，涟漪要早于第一颗星，最后只有蒸汽叹气。
            self.assertLess(peak(at["touch"] - 6, at["touch"] - 2), .01)
            self.assertGreater(peak(at["touch"], at["touch"] + 2), .21)
            self.assertGreater(peak(at["pounce"], at["hide"]), .04)


if __name__ == "__main__":
    unittest.main()
