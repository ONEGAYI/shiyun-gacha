"""在成盘网格上量刀工、挂芡和端盘时的承托。单位为厘米。"""
from collections import Counter
from functools import cache
import unittest

import numpy as np

from noodler import _Surface
from recipes import Recipe, dish


@cache
def _plate(slug):
    return dish(Recipe("pork_wok", slug, slug))


def _parts(slug, name):
    return [p for p in _plate(slug).parts if p.name == name]


def _span(part):
    # 一圈卡尺，量俯视下的最长径和最窄宽，不能用摆盘方向代替食材的长轴。
    angles = np.linspace(0, np.pi, 64, endpoint=False)
    width = np.ptp(np.asarray(part.verts)[:, :2] @ [np.cos(angles), np.sin(angles)], axis=0)
    return width.max(), width.min()


class PorkWok(unittest.TestCase):
    def test_long_green_arcs_among_shorter_light_pork_strips(self):
        greens = _parts("pepper_pork", "青椒丝")
        pork = _parts("pepper_pork", "肉丝")
        self.assertGreater(len(greens), 25)
        self.assertGreater(len(pork), 30)
        length, width = np.median([_span(p) for p in greens], axis=0)
        self.assertGreater(length, 5.)
        self.assertTrue(.9 < width < length/2.5)  # 椒壳有弧度，不能是笔直的细棍
        meat_length, meat_width = np.median([_span(p) for p in pork], axis=0)
        self.assertTrue(3. < meat_length < length and meat_length > 3*meat_width)
        for p in greens:
            red, green, _ = np.asarray(p.colors).T
            self.assertGreater(np.median(green-red), 40)
            self.assertGreater(np.ptp(green), 40)  # 翠皮和浅色切面
        self.assertGreater(np.median(np.vstack([p.colors for p in pork])[:, 1]), 115)

    def test_farmhouse_has_curled_marbling_and_hollow_chillies(self):
        pork = _parts("farmhouse_pork", "煸五花")
        chilli = _parts("farmhouse_pork", "斜切青辣椒")
        self.assertGreater(len(pork), 12)
        self.assertGreater(len(chilli), 10)
        for p in pork:
            length, width = _span(p)
            self.assertTrue(2.7 < length < 6. and width > 1.35)
            self.assertGreater(np.ptp(np.asarray(p.verts)[:, 2]), .62)
            green = np.asarray(p.colors)[:, 1]
            self.assertGreater(np.mean(green > 155), .08)  # 煸透的浅金肥层
            self.assertGreater(np.mean(green < 95), .15)
        for p in chilli:
            # 两个斜刀口由内壁接通。闭合三角网格有一个贯穿孔，欧拉示性数为零。
            self.assertEqual(2*len(p.verts)-len(p.faces), 0)
            self.assertGreater(_span(p)[1], .95)
            red, green, _ = np.asarray(p.colors).T
            self.assertGreater(np.mean(green-red > 35), .35)
            self.assertGreater(np.ptp(green), 90)
        self.assertTrue(_parts("farmhouse_pork", "蒜片"))

    def test_slanted_lips_show_light_pith_and_seeds(self):
        caps = _parts("farmhouse_pork", "斜切青辣椒")
        self.assertGreater(len(caps), 10)
        for p in caps:
            red, green, _ = np.asarray(p.colors).T
            self.assertGreater(np.mean((red > 173) & (green > 190)), .04)
            self.assertLess(green.min(), 90)  # 虎皮斑
        seeds = _parts("farmhouse_pork", "辣椒籽")
        self.assertGreaterEqual(len(seeds), 4)
        for seed in seeds:
            self.assertLess(_span(seed)[0], .36)

    def test_thin_sauce_does_not_form_an_even_ring_outside_the_food(self):
        pool, = _parts("yuxiang_pork", "酱汁底 · 鱼香薄芡")
        points = np.asarray(pool.verts)
        radii = np.linalg.norm(points[points[:, 2] == 0, :2], axis=1)
        self.assertGreater(np.ptp(radii), .55)
        solids = _parts("yuxiang_pork", "肉丝") + _parts("yuxiang_pork", "木耳丝")
        heap = np.vstack([p.verts for p in solids])
        self.assertLess(radii.mean(), np.linalg.norm(heap[:, :2], axis=1).max())

    def test_fish_fragrant_sauce_clings_to_julienne(self):
        pool, = _parts("yuxiang_pork", "酱汁底 · 鱼香薄芡")
        surface = np.asarray(pool.verts)
        self.assertAlmostEqual(surface[:, 2].min(), 0.)
        self.assertTrue(.025 < surface[:, 2].max() < .12)
        self.assertLess(pool.rough, .25)
        self.assertLess(np.linalg.norm(surface[:, :2], axis=1).max(), 7.8)
        for name in ("肉丝", "木耳丝", "笋丝", "胡萝卜丝"):
            parts = _parts("yuxiang_pork", name)
            self.assertGreater(len(parts), 8)
            length, width = np.median([_span(p) for p in parts], axis=0)
            self.assertGreater(length, 2.8)
            self.assertGreater(length, width*2.25)
            red, green, blue = np.median(np.vstack([p.colors for p in parts]), axis=0)
            if name == "肉丝":
                self.assertGreater(red-green, 80)
                self.assertLess(max(p.rough for p in parts), .28)
            elif name == "木耳丝":
                self.assertLess(red, 85)
                self.assertGreater(width, .85)
            elif name == "胡萝卜丝":
                self.assertTrue(red > 215 and green-blue > 35 and width < .85)
            else:
                self.assertGreater(green, 142)

    def test_closed_solids_rest_on_each_other_and_clear_the_rim(self):
        for slug in ("pepper_pork", "farmhouse_pork", "yuxiang_pork"):
            with self.subTest(slug=slug):
                k = _plate(slug)
                plate, = (p for p in k.parts if p.name == "青釉 · 碟")
                china = np.asarray(plate.verts)
                flat = np.linalg.norm(china[china[:, 2] == 0, :2], axis=1).max()
                slide = np.ptp(china[:, 0])*np.hypot(.014, .0105)
                top = _Surface()
                food = [p for p in k.parts if p.name not in ("青釉 · 碟", "描金口", "靛青线", "青弦纹")]
                points = np.vstack([p.verts for p in food])
                self.assertTrue(2.5 < points[:, 2].max() < 6.5)
                self.assertGreater(np.ptp(points[:, :2], axis=0).min(), 12.)
                for p in food:
                    if not p.name.startswith("酱汁底"):
                        edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                        self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                        xyz = np.asarray(p.verts)
                        self.assertLess(np.linalg.norm(xyz[:, :2], axis=1).max() + slide, flat)
                        self.assertGreaterEqual(xyz[:, 2].min(), -1e-7)
                        gap = min(z-max(0, top(x, y)) for x, y, z in p.verts)
                        self.assertTrue(-.09 < gap < .05, (p.name, gap))
                    top.add(p)


if __name__ == "__main__":
    unittest.main()
