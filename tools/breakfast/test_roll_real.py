"""粢饭团与鸡蛋三明治的实模切面、层次和承托，长度为厘米。"""
from collections import Counter
from random import Random
import unittest

import numpy as np

from kitchen import Kitchen
from picnic import _rice_half
from recipes import MENU, dish


def outline(parts):
    """投影到一圈射线，取每个方向最远的点，不绑定握扁的方向。"""
    xy = np.array([v[:2] for p in parts for v in p.verts])
    angles = np.linspace(0, 2*np.pi, 48, endpoint=False)
    return (xy @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)


def widths(edge):
    return sum(np.split(edge, 2))


def surface(part):
    a, b, c = np.asarray(part.verts)[part.faces].transpose(1, 0, 2)
    return np.linalg.norm(np.cross(b-a, c-a), axis=1).sum() / 2


class RiceRoll(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 轴向切面在各自局部 XY，先量切口，再用餐单成品检查盘面。
        rng = Random(3015)
        cls.halves = []
        for standing in (True, False):
            k = Kitchen()
            _rice_half(k, rng, standing)
            cls.halves.append(k.parts)

    def test_rice_grains_are_pressed_into_a_continuous_skin(self):
        for half in self.halves:
            rice = [p for p in half if "糯米" in p.name]
            areas = [surface(p) for p in rice]
            # 撕口允许露出零星米粒；整身不能靠一层独立凸粒堆出。
            self.assertGreater(max(areas) / sum(areas), .8)
            skin = rice[areas.index(max(areas))]
            self.assertLess(skin.rough, .4)
            # 米粒仍有亮肩和半透的米缝，不是一整片纯色的外皮。
            light = np.mean(skin.colors, axis=1)
            self.assertGreater(np.percentile(light, 90) - np.percentile(light, 10), 12)

    def test_hand_pressure_flattens_the_roll_without_exposing_its_filling(self):
        for half in self.halves:
            rim = outline([p for p in half if "糯米" in p.name])
            for name in ("油条", "肉松", "榨菜"):
                filling = [p for p in half if p.name.startswith(name)]
                self.assertTrue(filling, name)
                self.assertGreater(min(rim - outline(filling)), .3, name)
            width = widths(rim)
            self.assertGreater(max(width)/min(width), 1.13)

    def test_main_piece_of_fried_dough_has_a_flattened_section(self):
        for half in self.halves:
            crust = max((p for p in half if p.name.startswith("油条")), key=surface)
            width = widths(outline([crust]))
            # 包进糯米的主段被捏扁，短边不及长边的三分之二。
            self.assertLess(min(width)/max(width), 2/3)

    def test_food_parts_close_at_their_seams_and_tips(self):
        for half in self.halves:
            for part in half:
                edges = Counter((a,b) for tri in part.faces
                                for a,b in zip(tri, tri[1:]+tri[:1]))
                self.assertTrue(all(n == edges[b,a] == 1 for (a,b),n in edges.items()), part.name)

    def test_both_halves_rest_on_the_flat_well(self):
        k = dish(next(r for r in MENU if r.slug == "rice_roll"))
        plate = Kitchen()
        plate.plate()
        food = k.parts[len(plate.parts):]
        pts = np.array([v for p in food for v in p.verts])
        self.assertGreaterEqual(pts[:, 2].min(), -1e-6)
        for side in (-1, 1):
            contact = pts[(side*pts[:, 0] > 0) & (pts[:, 2] < 1e-6), :2]
            self.assertGreater(np.ptp(contact, axis=0).min(), .5)
        self.assertLess(np.linalg.norm(pts[pts[:, 2] < .1, :2], axis=1).max(), 7.8)


class EggSandwich(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k = dish(next(r for r in MENU if r.slug == "sandwich"))
        plate = Kitchen()
        plate.plate()
        cls.food = k.parts[len(plate.parts):]

    @staticmethod
    def thin_extent(part):
        # 吐司可平放或倚烤边站立，沿部件自身最薄的主轴量，不把高度当厚度。
        pts = np.array(part.verts)
        _, axes = np.linalg.eigh(np.cov(pts.T))
        return np.ptp(pts @ axes[:, 0])

    def test_bread_has_a_full_crumb_between_the_two_crusts(self):
        thickness = [self.thin_extent(p) for p in self.food
                     if p.name.startswith("吐司")]
        self.assertGreaterEqual(len(thickness), 2)
        # 每片吐司在压过边之后，中央仍要有一厘米以上的蓬松内瓤。
        self.assertGreater(min(thickness), 1.)

    def test_egg_salad_is_bound_not_a_pile_of_dice(self):
        bulk = sum(surface(p) for p in self.food if p.name == "碎蛋沙拉")
        pieces = sum(surface(p) for p in self.food if "碎蛋" in p.name and p.name != "碎蛋沙拉")
        self.assertGreater(bulk, 0)
        self.assertGreater(bulk / (bulk+pieces), .75)

    def test_lettuce_folds_over_the_edge(self):
        leaves = [self.thin_extent(p) for p in self.food if "生菜" in p.name]
        self.assertGreaterEqual(len(leaves), 2)
        # 可见叶缘在夹层上下翻起，不能只是夹一片沿盘面平铺的绿色薄板。
        self.assertGreater(np.median(leaves), .65)

    def test_cut_eggs_are_separate_in_the_phone_view(self):
        yolks = [np.array(p.verts).mean(axis=0) for p in self.food if "溏心蛋蛋黄" in p.name]
        self.assertEqual(len(yolks), 2)
        # TR01 会按 (.11, -1) 正面重新取景；两刀的蛋黄不能叠在同一列。
        self.assertGreater(np.ptp([x+.11*y for x,y,z in yolks]), .9)

    def test_sandwich_rests_on_the_plate_not_the_lip(self):
        pts = np.array([v for p in self.food for v in p.verts])
        self.assertAlmostEqual(pts[:, 2].min(), 0., places=5)
        contact = pts[pts[:, 2] < 1e-6, :2]
        self.assertGreater(np.ptp(contact, axis=0).min(), 1.)
        self.assertLess(np.linalg.norm(pts[pts[:, 2] < .1, :2], axis=1).max(), 7.8)


if __name__ == "__main__":
    unittest.main()
