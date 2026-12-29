"""用手机食器的原始厘米网格检查双拼的断口、酸奶承托面和配料位置。"""
from math import hypot
import unittest

import numpy as np

from recipes import MENU, dish
from tray_mesh import RIGID


def parts(slug):
    return dish(next(r for r in MENU if r.slug == slug)).parts


def rim(part):
    # 只有一张三角面使用的边就是切口。按坐标比两侧，不能只在少数采样点粘住。
    faces = np.array(part.faces)
    edges = np.stack((faces, np.roll(faces, 1, axis=1)), axis=2).reshape(-1, 2)
    pairs, uses = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    ids = np.unique(pairs[uses == 1])
    return {tuple(v) for v in np.round(np.array(part.verts)[ids], 6)}


def surface_at(surface, x, y):
    # 落点可能在两圈顶点之间；取实际承托三角形，而非配方的连续曲面。
    a, b, c, det = surface
    dx, dy = x-a[:, 0], y-a[:, 1]
    u = (dx*c[:, 1] - dy*c[:, 0])/det
    v = (dy*b[:, 0] - dx*b[:, 1])/det
    i = np.flatnonzero((u >= -1e-7) & (v >= -1e-7) & (u+v <= 1.0000001))[0]
    return a[i, 2] + u[i]*b[i, 2] + v[i]*c[i, 2]


class Steamed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.food = parts("corn_yam")

    def test_kernels_are_wider_than_their_pitch_with_a_broken_end(self):
        cores = [np.array(p.verts) for p in self.food if p.name == "玉米芯"]
        self.assertEqual(len(cores), 2)
        upright = max(cores, key=lambda v: np.ptp(v[:, 2]))
        xy = upright[:, :2].mean(axis=0)
        top = upright[:, 2].max()
        heights, ratios, ends, sideways = [], [], [], []
        for p in self.food:
            if p.name != "玉米粒":
                continue
            v = np.array(p.verts)
            x, y = v[:, :2].mean(axis=0)-xy
            if hypot(x, y) > 2.7:
                sideways.append(v[:, 2].min())
                continue
            if v[:, 2].max() > top-.4:
                ends.append(v[:, 2].max())
            elif v[:, 2].min() > .35:
                width = np.ptp(v[:, :2] @ [-y, x])/hypot(x, y)
                heights.append(np.ptp(v[:, 2]))
                ratios.append(width/heights[-1])
        self.assertAlmostEqual(upright[:, 2].min(), 0., delta=.025)
        self.assertAlmostEqual(min(sideways), 0., delta=.025)
        self.assertGreater(np.median(ratios), 1.25)
        self.assertGreater(np.std(heights), .035)  # 粒长不全相同
        self.assertGreater(np.ptp(ends), .1)      # 穗端不是一刀削平的圆环

    def test_yam_peels_back_from_the_break_without_a_gap(self):
        skins = [p for p in self.food if p.name == "薯皮"]
        flesh = [rim(p) for p in self.food if p.name == "蜜薯瓤"]
        self.assertEqual(len(skins), 2)
        self.assertEqual(len(flesh), 2)
        for skin in skins:
            self.assertAlmostEqual(min(z for _, _, z in skin.verts), 0., delta=.025)
            edge = rim(skin)
            self.assertTrue(any(edge == cut for cut in flesh))
            self.assertGreater(np.ptp([z for _, _, z in edge]), 1.)


class Parfait(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.food = parts("yogurt")
        cls.cream = next(p for p in cls.food if p.name == "酸奶")

    def test_spoon_folds_have_depth_away_from_the_cup_wall(self):
        z = [z for x, y, z in self.cream.verts if hypot(x, y) < 4.8]
        self.assertGreater(np.ptp(np.percentile(z, [5, 95])), .32)

    def test_sliced_strawberries_have_seeds_at_the_cut_and_no_folded_face(self):
        skin = [rim(p) for p in self.food if p.name == "草莓"]
        seeds = np.array([np.mean(p.verts, axis=0) for p in self.food if p.name == "草莓籽"])
        cuts = [p for p in self.food if p.name == "草莓果心"]
        self.assertTrue(cuts)
        for cut in cuts:
            edge = rim(cut)
            self.assertTrue(any(edge == border for border in skin))
            distances = np.linalg.norm(seeds[:, None, :]-list(edge), axis=2)
            self.assertGreaterEqual(np.count_nonzero(distances.min(axis=1) < .08), 4)
            a, b, c = np.array(cut.verts)[cut.faces].transpose(1, 0, 2)
            normals = np.cross(b-a, c-a)
            self.assertTrue((normals @ normals.sum(axis=0) > 0).all())

    def test_fruit_and_granola_sink_partway_even_during_the_dish_slide(self):
        a, b, c = np.array(self.cream.verts)[self.cream.faces].transpose(1, 0, 2)
        b, c = b-a, c-a
        surface = a, b, c, b[:, 0]*c[:, 1] - b[:, 1]*c[:, 0]
        # 落盘最大余动 0.0175 杯径；由 TR01 的斜前方视轴转回厨房坐标。
        width = max(np.ptp(np.array(p.verts)[:, 0]) for p in self.food)
        d = width*.014/hypot(1., .11)
        for p in self.food:
            fixed = p.name.split("·")[0].strip() in RIGID
            self.assertEqual(fixed, p.name.startswith(("青釉", "杯弦纹", "酸奶")))
            if fixed:
                continue
            self.assertLess(max(hypot(x, y) for x, y, _ in p.verts)+width*.0175, 6.43)
            grain = p.name in ("脆粒", "烤燕麦碎")
            if not grain and p.name not in ("蓝莓", "草莓", "蕉片"):
                continue
            x, y, z = min(p.verts, key=lambda v: v[2])
            h = np.ptp(np.array(p.verts)[:, 2])
            for side in (-1, 0, 1):
                dx, dy = d*(side-.0825*abs(side)), d*(.11*side+.75*abs(side))
                fraction = (surface_at(surface, x+dx, y+dy)-z)/h
                with self.subTest(part=p.name, side=side, xy=(round(x, 1), round(y, 1))):
                    self.assertGreater(fraction, .18 if p.name == "蓝莓" else .045)
                    self.assertLess(fraction, .75 if grain else .59)

    def test_berries_have_dark_skin_under_patches_of_pale_bloom(self):
        berries = [p for p in self.food if p.name == "蓝莓"]
        self.assertTrue(berries)
        for p in berries:
            rgb = np.array(p.colors)
            light = rgb[rgb[:, 1] >= np.percentile(rgb[:, 1], 85)]
            self.assertLess(light[:, 2].mean()-light[:, 1].mean(), 39)
            self.assertGreater(np.ptp(np.percentile(rgb[:, 1], [20, 90])), 65)


if __name__ == "__main__":
    unittest.main()
