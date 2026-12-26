"""V16.1 换曲时只取晨光版的环境与动作，不经过音乐和总线处理。"""
import importlib.util
import os
from pathlib import Path
import unittest

import numpy as np

import morning


ROOT = Path(os.environ.get("TRIPTYCH_ROOT", Path(__file__).resolve().parents[2]))


class TestBed(unittest.TestCase):
    def test_original_effects_without_score_or_mastering(self):
        spec = importlib.util.spec_from_file_location("stage_sound", ROOT / "tools/art/sound/mix.py")
        desk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(desk)
        read = desk.read

        def read_effect(name):
            self.assertIn(name, ("air", "foley"))
            return read(name)

        desk.read = read_effect
        bed = morning.effects(desk, ROOT / "tools/triptych/take1.csv")
        self.assertEqual(bed.shape, (547200, 2))
        self.assertEqual(bed.dtype, np.float64)
        self.assertTrue(np.isfinite(bed).all())
        self.assertFalse(bed[0].any())
        self.assertFalse(bed[681 * 800:].any())

        # 重构前将晨光乐轨置零、在总线增益和 tanh 前取各拍首个立体声采样。
        # 覆盖淡入、墩筷、触梁、撞镜和尾响、回抓、落盘、推盘、淡出。
        reference = {
            4: (-.000022500183, -.000336263896),
            56: (-.092332746634, -.104112842761),
            270: (-.057227664566, -.056827976287),
            334: (.509670619787, .507855123991),
            352: (.002674787999, .000543506318),
            401: (-.017835987927, -.017696494939),
            469: (-.145163460761, -.142027984943),
            535: (-.010875959887, -.006065576558),
            665: (.000112584577, .000271162153),
        }
        for frame, stereo in reference.items():
            with self.subTest(frame=frame):
                np.testing.assert_allclose(bed[frame * 800], stereo, atol=1e-10, rtol=0)


if __name__ == "__main__":
    unittest.main()
