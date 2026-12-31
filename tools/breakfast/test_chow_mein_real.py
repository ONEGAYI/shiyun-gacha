"""直接量两盘炒面的落点、面径、切法和色泽，单位为厘米。"""
import unittest

import numpy as np

from chow_mein import egg_chow_mein, pork_chow_mein
from kitchen import Kitchen
from noodler import _Surface
from tray_mesh import RIGID


def portions(parts, name):
    return [p for p in parts if p.name == name]


def spans(part):
    # 按各自的主轴量肉丝和蛋片，不把斜搭的角度算进厚度。
    v = np.array(part.verts)
    _, axes = np.linalg.eigh(np.cov(v.T))
    return np.sort(np.ptp(v @ axes, axis=0))


def diameter(strand):
    # 细长圆面的体积/表面积约等于直径的四分之一。面有回折，不能量包围盒。
    a, b, c = np.asarray(strand.verts)[strand.faces].transpose(1, 0, 2)
    cross = np.cross(b-a, c-a)
    volume = np.einsum("ij,ij->", a, cross)/6
    return 4*volume / (np.linalg.norm(cross, axis=1).sum()/2)


class ChowMein(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plates = {}
        for recipe in (egg_chow_mein, pork_chow_mein):
            k = Kitchen()
            recipe(k)
            k.validate()
            cls.plates[recipe] = k.parts

    def test_food_stays_in_the_well_through_the_landing_slide(self):
        for recipe, parts in self.plates.items():
            with self.subTest(dish=recipe.__name__):
                plate, = portions(parts, "青釉 · 碟")
                china = np.array(plate.verts)
                size = np.ptp(china[:, 0])
                self.assertLess(china[:, 2].min(), -.5)
                mobile = [p for p in parts if p.name.split("·")[0].strip() not in RIGID]
                self.assertTrue(mobile)
                pts = np.vstack([p.verts for p in mobile])
                self.assertAlmostEqual(pts[:, 2].min(), 0.)
                foot = pts[pts[:, 2] < .001, :2]
                self.assertGreater(np.ptp(foot, axis=0).min(), size*.46)
                self.assertTrue(2.5 < pts[:, 2].max() < 6.)
                top = _Surface()
                top.add(plate)
                for sign in (-1, 1):
                    moved = pts[:, :2] + size*np.array([.014*sign, -.0105])
                    self.assertLess(np.linalg.norm(moved, axis=1).max(), size*.45)
                    for (x, y), z in zip(moved, pts[:, 2]):
                        if z < 1.32:
                            self.assertGreaterEqual(z + 1e-6, top(x, y))

    def test_every_strand_and_topping_touches_the_food_or_plate_below(self):
        for recipe, parts in self.plates.items():
            food = _Surface()
            for p in parts:
                if p.name.split("·")[0].strip() in RIGID:
                    continue
                gap = min(z-max(0., food(x, y)) for x, y, z in p.verts)
                self.assertTrue(-.12 <= gap <= .025, (recipe.__name__, p.name, gap))
                food.add(p)

    def test_round_oiled_wheat_noodles_are_lighter_with_egg(self):
        greens = {}
        for recipe, parts in self.plates.items():
            noodles = portions(parts, "炒面")
            self.assertGreater(len(noodles), 30)
            self.assertTrue(.29 < np.median([diameter(p) for p in noodles]) < .49)
            self.assertTrue(all(.15 < p.rough < .34 for p in noodles))
            red, green, blue = np.vstack([p.colors for p in noodles]).T
            self.assertGreater(np.median(red-green), 32)
            self.assertGreater(np.median(green-blue), 41)
            self.assertGreater(np.ptp(green), 40)
            greens[recipe] = np.median(green)
        self.assertGreater(greens[egg_chow_mein] - greens[pork_chow_mein], 24)

    def test_scrambled_egg_is_a_mix_of_soft_folds_and_little_curds(self):
        parts = self.plates[egg_chow_mein]
        egg = portions(parts, "炒蛋")
        self.assertGreaterEqual(len(egg), 10)
        thickness, width, length = np.array([spans(p) for p in egg]).T
        self.assertGreater(length.max(), 2.)
        self.assertLess(length.min(), 1.2)
        self.assertGreater(np.median(width/thickness), 1.6)
        self.assertGreater(np.median(thickness), .26)
        r, g, b = np.median(np.vstack([p.colors for p in egg]), axis=0)
        self.assertTrue(r > 230 and g > 165 and b < 114)
        leaves = portions(parts, "卷心菜")
        self.assertGreaterEqual(len(leaves), 4)
        self.assertGreater(np.median([spans(p)[1] for p in leaves]), 1.)
        self.assertFalse(portions(parts, "肉丝"))

    def test_pork_is_short_browned_strips_not_minced_meat_or_more_noodles(self):
        parts = self.plates[pork_chow_mein]
        pork = portions(parts, "肉丝")
        self.assertGreaterEqual(len(pork), 10)
        _, width, length = np.array([spans(p) for p in pork]).T
        self.assertTrue(2.8 < np.median(length) < 5.5)
        self.assertTrue(.52 < np.median(width) < 1.25)
        self.assertGreater(np.median(length/width), 3.5)
        red, green, blue = np.vstack([p.colors for p in pork]).T
        self.assertTrue(155 < np.median(red) < 220)
        self.assertGreater(np.ptp(green), 38)
        self.assertLess(np.median(green-blue), 39)
        self.assertGreaterEqual(len(portions(parts, "葱段")), 5)
        self.assertGreaterEqual(len(portions(parts, "香菇片")), 3)
        self.assertFalse(portions(parts, "炒蛋"))


if __name__ == "__main__":
    unittest.main()
