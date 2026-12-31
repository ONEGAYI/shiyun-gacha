"""在厘米制成品上检查咖啡杯的支承、杯耳净空和拉花留白。"""
import unittest

import numpy as np

from coffee import coffee
from kitchen import Kitchen


def _radii(points):
    return np.hypot(points[:, 0], points[:, 1])


def _section(part, height):
    # 水平切过实体，杯壁最近一圈是内壁，最远一圈是外壁。
    a = np.asarray(part.verts)[part.faces]
    b = np.roll(a, 1, axis=1)
    hit = (a[:, :, 2] > height) != (b[:, :, 2] > height)
    a, b = a[hit], b[hit]
    t = (height-a[:, 2]) / (b[:, 2]-a[:, 2])
    return _radii(a + (b-a)*t[:, None])


class Coffee(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k = Kitchen()
        coffee(k)
        k.validate()
        cls.parts = k.parts
        cls.cup = next(p for p in k.parts if p.name == "青釉 · 咖啡杯")
        cls.liquid = next(p for p in k.parts if p.name == "咖啡 · 醇液")

    def test_low_cup_rests_on_saucer_and_has_an_open_handle(self):
        cup = np.asarray(self.cup.verts)
        plate = np.asarray(next(p.verts for p in self.parts if p.name == "青釉 · 碟"))
        foot = cup[cup[:, 2] == cup[:, 2].min()]
        self.assertAlmostEqual(foot[0, 2], plate[_radii(plate) <= _radii(foot).max(), 2].max())
        self.assertGreater(np.ptp(foot[:, 0]), 4.)
        height = np.ptp(cup[:, 2])
        self.assertTrue(.4 < height / np.ptp(cup[:, 0]) < .62)
        ear = next(p for p in self.parts if p.name == "青釉 · 杯耳")
        # 杯耳留在配碟轮廓以内，入格时不能和描金碟沿挤成一条线。
        self.assertGreater(_radii(plate).max() - _radii(np.asarray(ear.verts)).max(), .35)
        for fraction in (.31, .80):
            z = fraction*height
            self.assertLess(_section(ear, z).min(), _section(self.cup, z).max())
        middle = .58*height
        self.assertGreater(_section(ear, middle).min() - _section(self.cup, middle).max(), 1.35)

    def test_meniscus_reaches_inner_wall_without_spilling(self):
        liquid = np.asarray(self.liquid.verts)
        lip = np.asarray(self.cup.verts)[:, 2].max()
        drink = np.concatenate([p.verts for p in self.parts if p.name.startswith("咖啡 · ")])
        self.assertTrue(.18 < lip-drink[:, 2].max() < .55)
        for z in np.unique(liquid[:, 2]):
            gap = _section(self.cup, z).min() - _radii(liquid[liquid[:, 2] == z]).max()
            self.assertGreaterEqual(gap, -.005)  # 环与切线之间的弦高
            if z == liquid[:, 2].max():
                self.assertLess(gap, .02)

    def test_milk_art_touches_dark_coffee_and_leaves_a_caramel_border(self):
        liquid = np.asarray(self.liquid.verts)
        top = liquid[:, 2].max()
        r = _radii(liquid)
        surface = liquid[r < 1., 2].max()
        rgb = np.asarray(self.liquid.colors)
        dark = rgb[(liquid[:, 2] >= surface) & (r < 3.6)].mean(axis=0)
        gold = rgb[(liquid[:, 2] >= surface) & (r > 4.15) & (r < 4.7)].mean(axis=0)
        self.assertLess(dark[1], 95)
        self.assertGreater(gold[1], dark[1]+40)
        area = 0.
        for part in self.parts:
            if part is self.liquid or not part.name.startswith("咖啡 · "):
                continue
            points = np.asarray(part.verts)
            self.assertLessEqual(_radii(points).max(), r[liquid[:, 2] == surface].max())
            self.assertTrue(points[:, 2].min() <= surface < points[:, 2].max() < top)
            if part.name != "咖啡 · 拉花":
                continue
            self.assertLess(_radii(points).max(), r.max()-.8)
            self.assertGreater(np.mean(part.colors, axis=0)[1], 205)
            a, b, c = points[part.faces].transpose(1, 0, 2)
            normals = np.cross(b-a, c-a)
            self.assertTrue((normals[:, 2] > 0).all())  # 沿花瓣回勾时表面不能折返
            area += normals[:, 2].sum()/2
        self.assertTrue(.15 < area/(np.pi*r.max()**2) < .40)
