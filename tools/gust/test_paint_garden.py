"""python -B tools/gust/test_paint_garden.py，合成色卡代替外部画稿。"""
from math import cos, radians, sin
import unittest

import cv2
import numpy as np

import lens


BASE = (251, 4, 249)


class PaintedGarden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import paint_garden
        cv2.setNumThreads(1)
        art = tuple(np.full((1672, 941, 3), c, np.uint8) for c in
                    ((46, 60, 115), (163, 178, 191), (101, 122, 134), (5, 250, 3)))
        # 标出 A 喙尖、B 翅尾和 C 台边爪尖；取材带入这些区域会串出绿色。
        art[0][681:715, 643:705] = (0, 255, 0)
        art[1][840:964, 800:887] = (0, 255, 0)
        art[2][1430:1470, :216] = (0, 255, 0)
        for image in art:
            image.setflags(write=False)
        cls.paint = staticmethod(paint_garden.build(art))

    def frame(self, f):
        im = np.full((lens.H, lens.W, 3), BASE, np.uint8)
        self.paint(im, f/lens.FPS)
        return im

    def pixel(self, im, f, xyz):
        x, y = lens.project(f/lens.FPS, xyz)
        self.assertTrue(0 <= x < 1 and 0 <= y < 1, (f, xyz, x, y))
        return tuple(im[round(y*lens.H), round(x*lens.W)])

    def test_open_centres_and_two_pecks_hit_the_right_stile(self):
        for f in (45, 52, 62):
            im = self.frame(f)
            for x, z in ((-16, 22), (-12, 22), (-16, 27), (-7, 26)):
                self.assertEqual(self.pixel(im, f, (x, 0, z)), BASE)
            for x, z in ((1.2, 11.76), (1.34, 11.42), (-7, 22)):
                self.assertNotEqual(self.pixel(im, f, (x, -1, z)), BASE)

    def test_no_bird_fragments_in_the_paint(self):
        for f in (0, 112, 174, 198):
            im = self.frame(f)
            self.assertFalse(np.any(im[..., 1].astype(int) - im[..., 2] > 70), f)

    def test_wind_separates_real_openings_on_both_sides(self):
        for f in (155, 165, 169):
            im = self.frame(f)
            for s, angle in zip((-1, 1), lens.opening(f/lens.FPS)):
                a = radians(angle)
                def point(u, y):
                    return s*(32-u*cos(a)-y*sin(a)), -u*sin(a)+y*cos(a), 22
                self.assertEqual(self.pixel(im, f, point(16, 0)), BASE)
                self.assertNotEqual(self.pixel(im, f, point(30.7, -1)), BASE)
            if f >= 165:
                self.assertEqual(self.pixel(im, f, (0, 0, 22)), BASE)

    def test_sill_registration_replay_and_exit(self):
        first = self.frame(105)
        for f in (93, 104, 133, 144, 181, 195):
            im = self.frame(f)
            for x in (-4, 0, 4):
                self.assertNotEqual(self.pixel(im, f, (x, -16, -.12)), BASE)
            if f == 181:
                self.assertEqual(self.pixel(im, f, (0, 4, 1)), BASE)
            if f <= 144:
                self.assertNotEqual(self.pixel(im, f, (0, -10, -22)), BASE)
        for f in (211, 215, 299):
            self.assertTrue(np.all(self.frame(f) == BASE))
        np.testing.assert_array_equal(first, self.frame(105))

    def test_stile_passes_in_front_of_sill_when_it_swings_past_the_lip(self):
        for f in (170, 172, 174):
            im = self.frame(f)
            a = radians(lens.opening(f/lens.FPS)[0])
            x, y = -32 + 31.92*cos(a), -31.92*sin(a)
            self.assertLess(y, -16)
            for z in (1, 2, 3, 4, 5):
                blue = self.pixel(im, f, (x, y, z))[0]
                self.assertLess(blue, 65, (f, z))  # 色卡里木料 B=46，石材 B≥101。


if __name__ == '__main__':
    unittest.main(verbosity=2)
