"""在《第一筷，给你》的实际放映帧和原始母带上检查四路拟音。"""
import importlib.util
import os
from pathlib import Path
import unittest

import numpy as np

from bamboo import soundstage


ROOT = Path(os.environ.get("TRIPTYCH_ROOT", Path(__file__).resolve().parents[2]))


class TestSoundstage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("stage_sound", ROOT / "tools/art/sound/mix.py")
        desk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(desk)
        cls.stems = soundstage(desk, ROOT / "tools/triptych/take1.csv")

    def test_stems(self):
        limits = {"room": (.045, .1), "gesture": (.10, .21),
                  "glass": (.45, .75), "serve": (.12, .24)}
        self.assertEqual(self.stems.keys(), limits.keys())
        for name, (lo, hi) in limits.items():
            with self.subTest(stem=name):
                x = self.stems[name]
                self.assertEqual(x.shape, (547200, 2))
                self.assertEqual(x.dtype, np.float64)
                self.assertTrue(lo <= np.max(abs(x)) <= hi)
                self.assertLess(np.max(abs(x[[0, -1]])), 1e-5)

    def test_main_contacts(self):
        for name, frame in (("gesture", 56), ("glass", 334), ("serve", 469)):
            peak = np.argmax(abs(self.stems[name]).max(axis=1))
            self.assertAlmostEqual(peak / 800, frame, delta=1, msg=name)

    def test_dish_body_dominates_the_chirp(self):
        # F469 前 50 ms 至后 100 ms：尖亮部分至少低于瓷胎中频 10 dB。
        x = self.stems["serve"][466 * 800:475 * 800]
        power = abs(np.fft.rfft(x * np.hanning(len(x))[:, None], axis=0)) ** 2
        hz = np.fft.rfftfreq(len(x), 1 / 48000)
        body = power[(hz >= 600) & (hz < 1400)].sum()
        self.assertLess(power[hz >= 1400].sum(), .1 * body)

    def test_continuous_motion(self):
        # 每 50 毫秒都应有可听的摩擦，回抓和星印处不应另起重音。
        for name, start, end, floor, ceiling in (
            ("room", 6, 666, .001, .1),
            ("glass", 370, 439, .002, .16),
            ("serve", 516, 552, .002, .12),
        ):
            with self.subTest(stem=name):
                part = self.stems[name][start * 800:end * 800]
                rms = np.sqrt(np.mean(part.reshape(-1, 2400, 2) ** 2, axis=(1, 2)))
                self.assertGreater(rms.min(), floor)
                self.assertLess(np.max(abs(part)), ceiling)
        self.assertGreater(np.max(abs(self.stems["glass"][342 * 800:344 * 800])), .003)
        for name in ("gesture", "glass", "serve"):
            self.assertFalse(self.stems[name][589 * 800:].any())


if __name__ == "__main__":
    unittest.main()
