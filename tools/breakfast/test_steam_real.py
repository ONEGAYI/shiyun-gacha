"""蒸点的剖面和落盘约束。用实际生成的厘米制网格，不锁定细分数。"""
from collections import Counter
from math import dist, hypot
from statistics import median
import unittest

from recipes import MENU, dish


def _parts(slug):
    return dish(next(r for r in MENU if r.slug == slug)).parts


def _center(vertices):
    return tuple((max(axis) + min(axis)) / 2 for axis in zip(*vertices))


def _closed(part):
    edges = Counter((a, b) for face in part.faces
                    for a, b in zip(face, (*face[1:], face[0])))
    return all(n == edges[b, a] == 1 for (a, b), n in edges.items())


class SteamedPastry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rolls = _parts("huajuan")
        cls.shaomai = _parts("shaomai")

    def test_twisted_dough_is_pressed_together_through_the_waist(self):
        rolls = [p for p in self.rolls if p.name == "发面卷"]
        self.assertEqual(len(rolls), 3)
        for roll in rolls:
            # 发酵后深层已经贴实，表面的层缝不能一直盘到几何中心。
            center = _center(roll.verts)
            with self.subTest(center=center):
                depth = min(dist(p, center) for p in roll.verts)
                self.assertGreater(depth, 1., "层缝过深，卷芯未压实")
                # 端头折回底部，没有敞开的切面；给落盘时的惯性留出 3.5 mm。
                self.assertTrue(_closed(roll))
                floor = [hypot(x, y) for x, y, z in roll.verts if z < .01]
                self.assertLess(max(floor), 7.8 - .35)

    def test_onion_is_chopped_flat_and_tucked_in_the_upper_pleats(self):
        greens = [(p, _center(p.verts)) for p in self.rolls if p.name == "葱花"]
        for roll in (p for p in self.rolls if p.name == "发面卷"):
            x, y, z = _center(roll.verts)
            chips = [(p, c) for p, c in greens if dist(c[:2], (x, y)) < 3.5 and c[2] > 1.5*z]
            with self.subTest(center=(x, y)):
                self.assertGreaterEqual(len(chips), 5)
                # 葱叶是扁片，最窄方向通常不到 1.6 mm，不是圆粒。
                radii = []
                for p, center in chips:
                    radii.append(min(dist(a, center) for a in p.verts))
                    self.assertLess(min(dist(a, center) for a in roll.verts), .12)
                self.assertLess(median(radii), .08)

    def test_shaomai_lip_gathers_close_to_the_rice(self):
        skins = [p for p in self.shaomai if p.name == "荷叶薄皮"]
        fillings = [p for p in self.shaomai if p.name == "油润糯米馅"]
        self.assertEqual(len(skins), 3)
        self.assertEqual(len(fillings), 3)
        for skin in skins:
            center = _center(skin.verts)[:2]
            filling = min(fillings, key=lambda p: dist(center, _center(p.verts)[:2]))
            with self.subTest(center=center):
                self.assertTrue(_closed(skin))
                foot = [hypot(x, y) for x, y, z in skin.verts if z < .01]
                self.assertLess(max(foot), 7.8 - .35)
                # 上沿贴着饭团，仅少数荷叶褶伸出；不应摊成一圈宽花瓣。
                top = max(z for x, y, z in skin.verts)
                rice = max(dist(p[:2], center) for p in filling.verts)
                rim = [dist(p[:2], center) for p in skin.verts if p[2] > top*.8]
                self.assertLess(median(rim) - rice, .35)
                self.assertGreater(max(rim) - median(rim), .25)

    def test_sticky_rice_grains_touch_the_filling_and_stay_inside_the_fold(self):
        rice = [p for p in self.shaomai if p.name == "酱油糯米"]
        for filling in (p for p in self.shaomai if p.name == "油润糯米馅"):
            middle = _center(filling.verts)[:2]
            grains = [p for p in rice if dist(_center(p.verts)[:2], middle) < 3.]
            with self.subTest(center=middle):
                self.assertGreater(len(grains), 40)
                # 酱汁将米粒黏在馅上，露出来的是压扁的长粒，不是圆豆。
                ratios = []
                for p in grains:
                    center = _center(p.verts)
                    radii = [dist(q, center) for q in p.verts]
                    ratios.append(max(radii) / min(radii))
                    # 米粒中心离最近的馅面采样点不超过半粒米长。
                    self.assertLess(min(dist(center, v) for v in filling.verts), .32)
                self.assertGreater(median(ratios), 2.4)
                self.assertTrue(_closed(filling))
                border = max(dist(p[:2], middle) for p in filling.verts)
                self.assertLessEqual(max(dist(v[:2], middle)
                                         for p in grains for v in p.verts), border + .04)
                for ingredient in ("香菇丁", "笋丁"):
                    pieces = [p for p in self.shaomai if p.name == ingredient
                              and dist(_center(p.verts)[:2], middle) < 3.]
                    self.assertTrue(0 < len(pieces) < len(grains) / 10)


if __name__ == "__main__":
    unittest.main()
