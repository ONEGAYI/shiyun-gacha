"""《坠阳拉灯》摄影、受力、揭菜和拟音契约。独立运行：python -B tools/supper/test_sun.py。"""
import unittest
from pathlib import Path
import sys
from unittest.mock import patch

import cv2
import numpy as np

if __package__:
    from . import sun
else:
    import sun


class SunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        table = np.full((1280, 720, 3), (57, 35, 28), np.uint8)
        empty = np.zeros((460, 640, 4), np.uint8)
        cv2.ellipse(empty, (320, 228), (285, 143), 0, 0, 360, (169, 82, 45, 255), -1)
        full = empty.copy()
        cv2.ellipse(full, (320, 228), (235, 110), 0, 0, 360, (33, 75, 186, 255), -1)
        for a in (table, empty, full):
            a.setflags(write=False)
        cls.frame = staticmethod(sun.build(table, empty, full))

    def test_seeking_and_diagonal_entry(self):
        start = self.frame(0)
        self.assertEqual((start.shape, start.dtype), ((1280, 720, 3), np.uint8))
        self.frame(7.3)
        self.assertTrue(np.array_equal(start, self.frame(0)))

        def center(im):
            y, x = np.where((im[..., 2] > 242) & (im[..., 1] > 170))
            self.assertGreater(x.size, 8500)
            return x.mean(), y.mean()

        x0, y0 = center(start)
        x1, y1 = center(self.frame(1.6))
        self.assertGreater(x1 - x0, 140)
        self.assertGreater(y1 - y0, 170)

    def test_gravity_load_and_rebound_in_room_coordinates(self):
        catch, slide, hit, click, recoil = (sun._pose(f) for f in (54, 96, 120, 141, 150))
        self.assertGreater(hit.y - slide.y, 330)
        self.assertGreater(slide.y - catch.y, 260)
        self.assertAlmostEqual(slide.bead_y, catch.bead_y)
        self.assertAlmostEqual(hit.bead_y, slide.bead_y)
        self.assertGreater(click.bead_y - hit.bead_y, 120)
        for p in (hit, click):
            self.assertAlmostEqual(p.y + p.ry, p.bead_y - sun.CAP, delta=1)
        self.assertGreater(click.bead_y - recoil.bead_y, 240)
        # 即使取景追着木珠下落，屏幕上的下拽也要能看见。
        def bead(p):
            return p.screen(450, p.bead_y)[1]

        self.assertGreater(bead(click) - bead(hit), 145)
        self.assertGreater(bead(click) - bead(recoil), 320)

    def test_wave_spreads_before_plate_which_keeps_its_size(self):
        def flanks(f):
            red = self.frame(f / 30)[720:984, :, 2]
            return np.mean(red[:, :105]), np.mean(red[:, -105:])

        for dark, lit in zip(flanks(140), flanks(162)):
            self.assertGreater(lit, dark + 45)
        for f in (218, 242, 269):
            im = self.frame(f / 30)
            # 直通 BGRA：中心是菜，两侧仍能读到同一宽度的碗沿。
            np.testing.assert_allclose(im[768, 360], (33, 75, 186), atol=4)
            for x in (82, 638):
                np.testing.assert_allclose(im[768, x], (169, 82, 45), atol=4)

    def test_foley_follows_the_pull_and_the_landing(self):
        class Track:
            def __init__(self):
                self.contacts = []

            def air(self, *args, **kw):
                pass

            def cut(self, clip, at, db, *args, **kw):
                self.contacts.append(round(at * 30))

            def china(self, at, db, *args, **kw):
                self.rim = round(at * 30)

        m = Track()
        with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1]/"lunch"), *sys.path]):
            sun.foley(m)
        self.assertIn(120, m.contacts)
        self.assertIn(141, m.contacts)
        self.assertEqual(m.rim, 210)


if __name__ == "__main__":
    unittest.main()
