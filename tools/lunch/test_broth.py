"""《一勺金澜》：用有色底片检查母景接拍与洗幕边界。"""
import unittest

import numpy as np
from PIL import Image

if __package__:
    from . import broth
else:
    import broth


class Studio:
    def __init__(self):
        self.spoons = []
        self.dish = (19, 54, 101)
        self.reveals = []

    def base(self, t, *, pan=0., tilt=0., zoom=1., bowl=True, spoon=True,
             props=True, blur=0.):
        return Image.new('RGB', (540, 1200), (5, 63, 78) if spoon else (3, 18, 33))

    def spoon(self, im, x, y, length=180., angle=-55., pitch=42., roll=0., lift=0.):
        self.spoons.append((x, y))

    def final(self, s):
        self.reveals.append(s)
        return Image.new('RGB', (540, 1200), self.dish)


class BrothTest(unittest.TestCase):
    def test_opening_matches_lunch(self):
        studio = Studio()
        self.assertEqual(broth.render(0., studio), studio.base(0.))

    def test_lift_soup_from_bowl_without_leaving_a_second_spoon(self):
        studio = Studio()
        for t in (.24, .72, 1.21):
            frame = broth.render(t, studio)
            self.assertEqual(frame.getpixel((0, 0)), (3, 18, 33))
        start, dip, raised = studio.spoons
        self.assertGreater(start[0], dip[0])
        self.assertGreater(start[1], dip[1])
        self.assertLess(raised[1], dip[1] - 80)
        red, green, blue = frame.getpixel(tuple(map(round, raised)))
        self.assertGreater(red, 170)
        self.assertGreater(green, blue + 35)

    def test_dive_through_the_stream(self):
        studio = Studio()
        frame = broth.render(1.68, studio)
        self.assertEqual((frame.mode, frame.size), ('RGB', (540, 1200)))
        # 进汤时流体充满四个角，不能留出一块母景底色。
        self.assertNotIn((3, 18, 33), frame.getdata())
        r, g, b = np.asarray(frame, dtype=int).transpose(2, 0, 1)
        self.assertGreater(np.mean((r > g) & (g > b+35)), .55)
        self.assertGreater(np.std(g), 20.)

    def test_neck_stays_on_the_spoon_as_the_drop_swells(self):
        # 第 45 帧：匙口仍在上沿，珠头已扑近下沿。汤线不能从画幅上端齐平截开。
        frame = np.asarray(broth.render(45/30, Studio()))
        # 右侧匙内仍有汤，左侧须完整露出天空。
        self.assertTrue(np.all(frame[55, :180] == [3, 18, 33]))
        self.assertGreater(np.sum(frame[950, :, 0] > 140), 400)

    def test_fly_past_garnishes_and_seek_back(self):
        studio = Studio()
        pepper = broth.render(2.94, studio)
        onion = broth.render(2.25, studio)
        self.assertEqual(pepper, broth.render(2.94, studio))
        r, g, b = np.asarray(onion, dtype=int).transpose(2, 0, 1)
        self.assertGreater(np.sum((g > r+20) & (g > b+70)), 6000)
        r, g, b = np.asarray(pepper, dtype=int).transpose(2, 0, 1)
        self.assertGreater(np.sum((r > 160) & (g < 54) & (b < 40)), 6000)

    def test_steam_seals_the_cut_and_leaves_the_dish_clear(self):
        studio = Studio()
        before = np.asarray(broth.render(170/30, studio), dtype=int)
        self.assertEqual(studio.reveals, [])
        cut = broth.render(171/30, studio)
        self.assertEqual(studio.reveals, [0.])
        self.assertGreater(before.min(), 155)
        self.assertLess(np.abs(before - np.asarray(cut)).mean(), 12)
        studio.dish = (229, 14, 7)
        self.assertEqual(cut, broth.render(5.7, studio))
        self.assertEqual(broth.render(6.28, studio), studio.final(.58))
        for t in (7.25, 269/30):
            frame = broth.render(t, studio)
            self.assertAlmostEqual(studio.reveals[-1], t-5.7)
            self.assertEqual(frame.crop((68, 155, 472, 890)).getextrema(),
                             tuple((c, c) for c in studio.dish))
        self.assertGreater(studio.spoons[-1][1], 890)

    def test_last_vapor_leaves_the_lower_edge_before_its_layer_ends(self):
        studio = Studio()
        frame = broth.render(187/30, studio)
        self.assertEqual(frame.crop((0, 1130, 540, 1200)),
                         studio.final(.53).crop((0, 1130, 540, 1200)))


if __name__ == '__main__':
    unittest.main()
