"""《影先开席》程序画稿：无需交付图也能核对摄影表。"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import cv2
import numpy as np


def _plates():
    table = np.full((1280, 720, 3), 151, np.uint8)
    empty = np.zeros((460, 640, 4), np.uint8)
    cv2.ellipse(empty, (320, 257), (284, 161), 0, 0, 360, (222, 155, 88, 255), -1)
    full = empty.copy()
    cv2.ellipse(full, (320, 228), (230, 113), 0, 0, 360, (10, 59, 237, 255), -1)
    for plate in (table, empty, full):
        plate.flags.writeable = False
    return table, empty, full


class ShadowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import shadow
        cls.take = staticmethod(shadow.build(*_plates()))

    def test_empty_then_dinner_independent_of_seek_order(self):
        dinner = self.take(269/30)
        for t in (0, 6):
            shot = self.take(t)
            self.assertEqual(shot.shape, (1280, 720, 3))
            self.assertEqual(shot.dtype, np.uint8)
            b, _, r = shot[725, 360]
            self.assertGreater(int(b), int(r)+25)
        b, _, r = dinner[768, 360]
        self.assertGreater(int(r), int(b)+140)
        np.testing.assert_array_equal(self.take(269/30), dinner)

    def test_shadow_leaves_its_footprint_and_leaps_back(self):
        def ink(f):
            return cv2.cvtColor(self.take(f/30), cv2.COLOR_BGR2GRAY) < 60

        long = ink(0)
        self.assertGreater(long[945:1170, 365:640].sum(), 23000)
        free = ink(72)
        self.assertLess(free[920:956].sum(), 1000)
        self.assertGreater(free[960:1200, 255:520].sum(), 7000)
        missed = ink(110)
        self.assertGreater(missed[1010:1200, :268].sum(), 5500)
        self.assertLess(missed[955:, 365:].sum(), 1200)
        overhead = ink(163)
        self.assertGreater(overhead[180:530, 110:590].sum(), 9200)
        returned = ink(232)
        self.assertGreater(returned[932:1030, 250:535].sum(), 3800)
        self.assertLess(returned[1060:].sum(), 600)

    def test_lamp_flickers_then_the_sunfleck_escapes(self):
        lit = self.take(0)
        blink = self.take(21/30)
        self.assertGreater(lit[740, 360].mean(), blink[740, 360].mean()+24)
        np.testing.assert_array_equal(lit[:410], blink[:410])  # 窗外不跟着室内灭灯
        # 霞斑先照在桌子左下，舔到影子前就躲回碗边。
        for f, x, y in ((78, 143, 1116), (109, 333, 1026)):
            b, g, r = map(int, self.take(f/30)[y, x])
            self.assertGreater(r, b+40)
            self.assertGreater(g, 188)

    def test_tail_passes_in_front_on_ascent_and_behind_on_descent(self):
        base = self.take(0)[640:790].astype('i')
        ceramic = (base[:, :, 0]-base[:, :, 2] > 55)
        for f, front in ((152, True), (176, False)):
            ink = self.take(f/30)[640:790, :, 2] < 50
            self.assertEqual(np.count_nonzero(ink & ceramic) > 500, front)

    def test_dive_kicks_the_bowl_before_the_food_blooms(self):
        def top(f):
            cyan = self.take(f/30)[:, 360].astype('i')
            return np.flatnonzero(cyan[:, 0]-cyan[:, 2] > 55)[0]

        self.assertLess(top(188), top(180)-42)
        self.assertGreater(top(195), top(188)+55)
        # F199 亮圈里已是饭，碗口两侧还空着；最后留足 1.6 秒，不再推碗。
        fill = self.take(199/30)[750].astype('i')
        self.assertGreater(fill[360, 2]-fill[360, 0], 75)
        self.assertGreater(fill[544, 0]-fill[544, 2], 35)
        self.assertEqual(top(221), top(269))
        still, end = self.take(221/30), self.take(269/30)
        np.testing.assert_array_equal(still[780:], end[780:])
        self.assertFalse(np.array_equal(still[410:615], end[410:615]))

    def test_foley_uses_one_clear_ceramic_landing(self):
        import shadow
        lunch = Path(__file__).resolve().parents[1] / 'lunch'
        with patch.object(sys, 'path', [str(lunch)]+sys.path):
            from foley import RATE, _Mix
            mix = _Mix(9, 27)
            shadow.foley(mix)
        self.assertEqual(mix.bus.shape, (9*RATE, 2))
        peak = np.max(abs(mix.bus.reshape(270, RATE//30, 2)), axis=(1, 2))
        self.assertTrue(np.all(np.isfinite(peak)))
        self.assertIn(int(peak.argmax()), (194, 195))
        for beat in (60, 106, 182):
            self.assertGreater(peak[beat-1:beat+2].max(), 2*peak[124:133].max())
        self.assertLess(peak[224:].max(), peak.max()*.16)


if __name__ == '__main__':
    unittest.main()
