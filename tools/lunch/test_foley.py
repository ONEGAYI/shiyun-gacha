"""午餐五案：用耳朵以外的办法核对时长、落点、左右位置和表演中的留白。"""
import unittest

import numpy as np

if __package__:
    from .foley import sound
else:
    from foley import sound


SHOTS = {
    "glaze": (5.9, 9.2),
    "skiff": (5.8, 9.4),
    "wind": (5.7, 8.8),
    "broth": (5.7, 9.0),
    "sunfish": (6.5, 9.5),
}


def rms(x, start, end):
    return np.sqrt(np.mean(x[round(48000 * start):round(48000 * end)] ** 2, axis=0))


class LunchFoley(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracks = {name: sound(name) for name in SHOTS}

    def test_stereo_pcm(self):
        for name, (_, length) in SHOTS.items():
            with self.subTest(name=name):
                x = self.tracks[name]
                self.assertEqual(x.shape, (round(48000 * length), 2))
                self.assertEqual(x.dtype, np.float32)
                self.assertTrue(np.isfinite(x).all())
                self.assertLessEqual(np.abs(x).max(), .85)
                self.assertFalse(np.array_equal(x[:, 0], x[:, 1]))
                self.assertLess(np.abs(x[[0, -1]]).max(), .001)

    def test_plate_seal_and_slot(self):
        for name, (t, _) in SHOTS.items():
            x = self.tracks[name]
            for offset in (.58, 1.10, 2.03):
                with self.subTest(name=name, offset=offset):
                    # 一帧内听到接触瞬态；拖盘摩擦和印前笔势不能盖住落点。
                    at = t + offset
                    i = round(at * 48000)
                    peak = abs(x[i-480:i+960]).max()
                    self.assertGreater(peak, .12)
                    self.assertGreater(peak, 1.6 * abs(x[i-4000:i-960]).max())

    def test_signature_cues(self):
        def level(name, start, end):
            return rms(self.tracks[name], start, end).mean()

        self.assertGreater(level("glaze", .92, 1.08), 2 * level("glaze", .40, .56))
        self.assertGreater(level("skiff", 5.60, 5.87), 2 * level("skiff", 1.45, 1.72))
        self.assertGreater(level("broth", 5.32, 5.58), 2 * level("broth", 6.08, 6.24))
        self.assertGreater(level("wind", 3.91, 4.32), 4 * level("wind", 4.85, 5.00))
        self.assertGreater(level("sunfish", 4.47, 4.69), 4 * level("sunfish", 3.28, 3.68))
        for name, left, right in (("sunfish", 2.83, 1.92), ("wind", 1.54, 4.21)):
            with self.subTest(name=name):
                a, b = rms(self.tracks[name], left, left + .05)
                self.assertGreater(a, b)
                a, b = rms(self.tracks[name], right, right + .05)
                self.assertGreater(b, a)

    def test_other_rate_and_repeat(self):
        x = sound("wind", rate=44100)
        self.assertEqual(x.shape, (388080, 2))
        self.assertEqual(x.dtype, np.float32)
        np.testing.assert_array_equal(sound("wind"), self.tracks["wind"])


if __name__ == "__main__":
    unittest.main()
