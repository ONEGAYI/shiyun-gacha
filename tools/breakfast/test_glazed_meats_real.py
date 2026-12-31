"""里脊、肋排与翅中：实测刀工、挂汁和惯性滑移余量，单位为厘米。"""
import unittest

import numpy as np

from glazed_meats import braised_ribs, cola_wings, sweet_sour_pork
from kitchen import Kitchen
from noodler import _Surface
from tray_mesh import RIGID


def _axes(part):
    """从水平轮廓恢复长短轴，不依赖配方指定的朝向。"""
    xy = np.asarray(part.verts)[:, :2]
    _, axes = np.linalg.eigh(np.cov(xy.T))
    long, short = (xy @ axes[:, ::-1]).T
    return long - (long.min()+long.max())/2, short


class GlazedMeats(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plates = {}
        for dish, name in ((sweet_sour_pork, "糖醋里脊条"),
                           (braised_ribs, "带骨肋排"), (cola_wings, "可乐翅中")):
            k = Kitchen()
            dish(k)
            k.validate()
            cls.plates[name] = k.parts

    def pieces(self, name):
        return [p for p in self.plates[name] if p.name == name]

    def test_whole_cuts_have_volume_and_closed_ends(self):
        for name in self.plates:
            with self.subTest(name=name):
                for p in self.pieces(name):
                    xyz, f = np.asarray(p.verts), np.asarray(p.faces)
                    a, b = f.ravel(), np.roll(f, 1, axis=1).ravel()
                    edges = a*len(xyz)+b
                    self.assertEqual(np.unique(edges).size, edges.size)
                    np.testing.assert_array_equal(np.sort(edges), np.sort(b*len(xyz)+a))
                    u, v, w = xyz[f].transpose(1, 0, 2)
                    self.assertGreater((u*np.cross(v, w)).sum()/6, 3.)
                    self.assertLess(p.rough, .30)

    def test_meat_rests_on_the_plate_or_lower_pieces_and_garnish_on_meat(self):
        for name, parts in self.plates.items():
            with self.subTest(name=name):
                china = np.asarray(next(p.verts for p in parts if p.name == "青釉 · 碟"))
                radius = china[:, 0].max()
                wall = sorted((x, z) for x, y, z in china if 0 <= x < .98*radius
                              and abs(y) < 1e-6 and z >= 0)
                r, h = np.asarray(wall).T
                top = _Surface()
                floor, upper = 0, 0
                for p in parts:
                    if p.name.split("·")[0].strip() in RIGID or p.name.startswith("酱汁底 · "):
                        continue
                    x, y, z = np.asarray(p.verts).T
                    # 同时考虑两个方向最大偏移和 64 边形盘沿的弦心。
                    reach = np.hypot(x, y) + .035*radius
                    self.assertLess(reach.max(), r.max())
                    self.assertTrue((z >= np.interp(reach, r*np.cos(np.pi/64), h)-1e-6).all())
                    if p.name == name:
                        gap = min(c-max(0., top(a, b)) for a, b, c in p.verts)
                        self.assertTrue(-.12 <= gap <= .01, (name, gap))
                        top.add(p)
                        floor += int(z.min() < .01)
                        upper += int(z.min() > .5)
                    else:
                        gap = min(c-top(a, b) for a, b, c in p.verts)
                        self.assertTrue(-.09 <= gap <= .01, (p.name, gap))
                self.assertGreaterEqual(floor, 3)
                self.assertGreaterEqual(upper, 2)
                # 盘心要拢成一份菜，不能只在外围排一圈，中间露出大片瓷底。
                grid = np.arange(-4., 4.01, .25)
                self.assertGreater(np.mean([top(x, y) > 0 for x in grid for y in grid
                                            if x*x+y*y < 16]), .90)

    def test_pork_is_bent_finger_width_strips_in_vermilion_batter(self):
        meat = self.pieces("糖醋里脊条")
        self.assertGreaterEqual(len(meat), 16)
        bends = []
        for p in meat:
            x, y = _axes(p)
            self.assertGreater(np.ptp(x), 2.25*np.ptp(y))
            self.assertTrue(1. < np.ptp(y) < 2.6)
            t = x/x.max()
            ends = (y[t < -.65].mean()+y[t > .65].mean())/2
            bends.append(abs(y[abs(t) < .15].mean()-ends))
        self.assertGreater(np.median(bends), .17)
        red, green, blue = np.vstack([p.colors for p in meat]).T
        self.assertGreater(np.median(red), 190)
        self.assertGreater(np.median(red-green), 100)
        self.assertGreater(np.median(green-blue), 30)
        self.assertGreater(np.ptp(np.percentile(green, [5, 95])), 48)
        seeds = [p for p in self.plates["糖醋里脊条"] if p.name == "白芝麻"]
        self.assertGreater(len(seeds), 35)
        for p in seeds:
            self.assertTrue(.21 < np.ptp(p.verts, axis=0).max() < .45)

    def test_sauce_under_all_three_dishes_stays_on_the_flat_well(self):
        for name, parts in self.plates.items():
            with self.subTest(name=name):
                pool, = (p for p in parts if p.name.startswith("酱汁底 · "))
                x, y, z = np.asarray(pool.verts).T
                self.assertAlmostEqual(z.min(), 0)
                self.assertTrue(.05 < z.max() < .17)
                self.assertTrue(5.5 < np.hypot(x, y).max() < 7.8)
                self.assertLess(pool.rough, .20)

    def test_cut_ribs_show_marrow_surrounded_by_bone_and_meat(self):
        ribs = self.pieces("带骨肋排")
        self.assertGreaterEqual(len(ribs), 8)
        front = 0
        for p in ribs:
            xyz = np.asarray(p.verts)
            r, g, b = np.asarray(p.colors).T
            bone = (r > 206) & (g > 135) & (b > 55)
            x, y = _axes(p)
            self.assertGreater(np.ptp(y), 2.)
            self.assertLess(np.median(r[~bone]), 166)
            self.assertGreater(np.median(r[~bone]-g[~bone]), 55)
            for end in (x, -x):
                ring = bone & (end > .5)
                self.assertGreater(np.ptp(y[ring]), .66)
                self.assertGreater(np.ptp(xyz[ring, 2]), .42)
                center = xyz[ring].mean(0)
                core = np.linalg.norm(xyz-center, axis=1) < .34
                self.assertTrue(np.any(core & (r < 124)))
                front += int((center-xyz.mean(0)) @ [.11, -1, 0] > 1.4)
        self.assertGreaterEqual(front, 3)
        self.assertGreaterEqual(sum(p.name == "葱花" for p in self.plates["带骨肋排"]), 6)

    def test_wings_are_flat_and_taper_to_a_caramel_edge(self):
        wings = self.pieces("可乐翅中")
        self.assertGreaterEqual(len(wings), 5)
        for p in wings:
            x, y = _axes(p)
            self.assertTrue(6 < np.ptp(x) < 9)
            self.assertTrue(2.7 < np.ptp(y) < 4.6)
            t = x/x.max()
            # 厚肩和窄关节宽度不同；去掉叠放带来的斜率后，翅中明显扁于肉团。
            widths = [np.ptp(y[(end > .55) & (end < .85)]) for end in (t, -t)]
            self.assertGreater(max(widths)-min(widths), .27)
            shoulder = [np.ptp(y[(end > .61) & (end < .84)]) for end in (t, -t)]
            self.assertGreater(max(shoulder), 1.4*min(shoulder))
            z = np.asarray(p.verts)[:, 2]
            plane = np.column_stack([x, y, np.ones_like(x)])
            flat = z - plane @ np.linalg.lstsq(plane, z, rcond=None)[0]
            self.assertLess(np.ptp(flat), .83*np.ptp(y))
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.median(r-g), 47)
            self.assertGreater(np.median(r[abs(t) < .45])-np.median(r[abs(t) > .88]), 26)
            self.assertLess(np.median(b), 54)


if __name__ == "__main__":
    unittest.main()
