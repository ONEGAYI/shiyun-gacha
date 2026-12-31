"""汉堡和薯条：切面、夹层、挂角及入格滑移，单位厘米。"""
from collections import Counter
from dataclasses import replace
from math import hypot
import unittest

import numpy as np

from burger_fries import burger, french_fries
from compact import _round_positions
from kitchen import Kitchen
from noodler import _Surface
from tray_mesh import RIGID, from_kitchen, refine_tops
from test_wok_favorites_real import _pierced


def _parts(k, name):
    return [p for p in k.parts if p.name == name]


def _rigid(p):
    return p.name.split("·")[0].strip() in RIGID


class BurgerAndFries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.burger, cls.fries = Kitchen(), Kitchen()
        for recipe, k in ((burger, cls.burger), (french_fries, cls.fries)):
            recipe(k)
            k.validate()

    def test_dome_has_toasted_skin_and_embedded_sesame(self):
        crown, = _parts(self.burger, "芝麻包顶")
        x, y, z = np.asarray(crown.verts).T
        self.assertGreater(np.ptp(z), .26*np.ptp(x))
        radius = np.hypot(x, y)
        self.assertGreater(z[radius < 2].max() - z[radius > 5].max(), 1.)
        r, g, b = np.median(crown.colors, axis=0)
        self.assertTrue(r > g+45 and g > b+38)
        self.assertGreater(np.ptp(crown.colors, axis=0)[1], 66)
        seeds = _parts(self.burger, "白芝麻")
        self.assertGreater(len(seeds), 45)
        self.assertGreater(np.ptp([np.mean(p.verts, axis=0)[0] for p in seeds]), 8.)
        skin = _Surface()
        skin.add(crown)
        for p in seeds:
            gap = [c-skin(a, b) for a, b, c in p.verts]
            self.assertTrue(-.12 < min(gap) < 0 and max(gap) > .03)
            self.assertGreater(np.mean(p.colors, axis=0)[1], 195.)

    def test_browned_patty_with_a_melted_corner_and_frilled_greens(self):
        k = self.burger
        beef, = _parts(k, "煎牛肉饼")
        x, y, z = np.asarray(beef.verts).T
        side = np.hypot(x, y) > 5
        self.assertGreater(np.ptp(z[side]), 1.35)
        r, g, b = np.asarray(beef.colors)[side].T
        self.assertTrue(np.median(g) < 100 and np.median(r-g) > 24)
        self.assertGreater(np.ptp(r), 75.)
        cheese, = _parts(k, "切达芝士")
        a, b, c = np.asarray(cheese.verts).T
        self.assertLess(c[b < -5.4].min(), z.max()-1.)
        self.assertGreater(c.max(), z.max()+.17)
        self.assertGreater(np.ptp(np.hypot(a, b)[c < z.max()-.06]), .3)
        self.assertTrue(np.all(np.median(cheese.colors, axis=0) > [230, 145, 10]))
        tomato, = _parts(k, "番茄片")
        self.assertLess(np.ptp(tomato.verts, axis=0)[2], 1.)
        self.assertGreater(np.mean(tomato.colors, axis=0)[0], 190.)
        greens = _parts(k, "卷边生菜")
        self.assertGreaterEqual(len(greens), 2)
        for p in greens:
            x, y, z = np.asarray(p.verts).T
            r, g, b = np.median(p.colors, axis=0)
            self.assertTrue(g > r+20 and g > b+55)
            self.assertGreater(np.ptp(z[np.hypot(x, y) > 5.5]), .5)
            self.assertGreater(np.ptp(x), 11.5)

    def test_tomato_is_visible_under_the_leaves_on_both_cameras(self):
        tomato, = _parts(self.burger, "番茄片")
        leaves = _parts(self.burger, "卷边生菜")
        for tilt in np.radians([39., 26.]):
            def edge(p):
                x, y, z = np.asarray(p.verts).T
                down = (.11*x-y)/hypot(.11, 1.)*np.sin(tilt)-z*np.cos(tilt)
                return np.array([max(down[abs(x+.11*y-u) < .6]) for u in range(-3, 4)])

            clear = edge(tomato)-np.max([edge(p) for p in leaves], axis=0)
            self.assertGreaterEqual(np.count_nonzero(clear > .2), 4)

    def test_fries_show_square_tips_golden_faces_and_darker_edges(self):
        sticks = _parts(self.fries, "原切薯条")
        self.assertGreaterEqual(len(sticks), 18)
        lengths, angles, bows = [], [], []
        for p in sticks:
            xyz = np.asarray(p.verts)
            _, axes = np.linalg.eigh(np.cov(xyz.T))
            d = xyz @ axes[:, -1]
            lengths.append(np.ptp(d))
            u, v = axes[:2, -1]
            angles.append(np.arctan2(v, u))
            # 比两端和中段的中心线，原切条略弯，不是一排笔直的木签。
            ends = [xyz[dist < .23].mean(0) for dist in (d-d.min(), d.max()-d)]
            middle = xyz[abs(d-(d.max()+d.min())*.5) < .7].mean(0)
            bows.append(np.linalg.norm((middle-np.mean(ends, axis=0)) @ axes[:, :2]))
            self.assertGreater(np.ptp(d), 4.5)
            r, g, b = np.asarray(p.colors).T
            self.assertTrue(np.median(r) > 220 and np.median(g-b) > 85)
            for distance in (d-d.min(), d.max()-d):
                tip = distance < .23
                # 端面投影到垂直于长轴的平面上，沿切口自身长短边量宽。
                xy = xyz[tip] @ axes[:, :2]
                a = np.linspace(0, np.pi/2, 32)
                width = np.ptp(xy @ np.array([np.cos(a), np.sin(a)]), axis=0)
                self.assertGreater(width.min(), .55)
                self.assertLess(width.max(), 1.5)
                self.assertGreater(np.mean(g[distance > 1.2])-np.min(g[tip]), 48)
        self.assertGreater(np.ptp(lengths), 3.)
        self.assertLess(abs(np.mean(np.exp(2j*np.asarray(angles)))), .8)
        self.assertGreater(np.median(bows), .19)

    def test_ketchup_stays_in_its_own_cup_clear_of_the_moving_fries(self):
        cup, = _parts(self.fries, "青釉 · 蘸碟")
        sauce, = _parts(self.fries, "酱汁底 · 番茄酱")
        self.assertTrue(_rigid(cup) and _rigid(sauce))
        self.assertAlmostEqual(min(z for x, y, z in cup.verts), 0.)
        lip = np.asarray(cup.verts)
        center = (lip.min(0)+lip.max(0))[:2]*.5
        rim = np.linalg.norm(lip[:, :2]-center, axis=1).max()
        x, y, z = np.asarray(sauce.verts).T
        self.assertLess(np.hypot(x-center[0], y-center[1]).max(), rim-.15)
        self.assertLess(np.ptp(x), 4.)
        self.assertLess(sauce.rough, .27)
        r, g, b = np.median(sauce.colors, axis=0)
        self.assertTrue(r > 160 and r > 3*g)
        well = _Surface()
        well.add(cup)
        self.assertLessEqual(abs(z.min() - well(*center)), .02)
        plate, = _parts(self.fries, "青釉 · 碟")
        floor = _Surface()
        floor.add(plate)
        self.assertTrue(all(z >= floor(x, y)-1e-6 for x, y, z in cup.verts))
        shift = np.ptp(plate.verts, axis=0)[0]*hypot(.014, .0105)
        for p in _parts(self.fries, "原切薯条"):
            self.assertGreater(np.linalg.norm(np.asarray(p.verts)[:, :2]-center, axis=1).min(), rim+shift)

    def test_each_solid_is_closed_supported_and_inside_the_plate(self):
        for k in (self.burger, self.fries):
            plate, = _parts(k, "青釉 · 碟")
            radius = np.ptp(plate.verts, axis=0)[0]*.5
            wall = sorted((x, z) for x, y, z in plate.verts
                          if abs(y) < 1e-6 and 0 <= x < .98*radius and z >= 0)
            radii, levels = np.asarray(wall).T
            support = _Surface()
            for p in k.parts:
                if _rigid(p):
                    continue
                edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                x, y, z = np.asarray(p.verts).T
                reach = np.hypot(x, y) + 2*radius*hypot(.014, .0105)
                self.assertLess(reach.max(), radii[-1])
                floor = np.interp(reach, radii*np.cos(np.pi/64), levels)
                self.assertTrue((z >= floor-1e-6).all(), p.name)
                gaps = np.array([c-max(0., support(a, b)) for a, b, c in p.verts])
                self.assertTrue(-.09 <= gaps.min() <= .03, (p.name, gaps.min()))
                if k is self.fries:
                    # 整根不能只靠一端支撑。下层薯条的棱也不能从两排采样间穿出。
                    xy = np.asarray(p.verts)[:, :2]
                    _, axes = np.linalg.eigh(np.cov(xy.T))
                    along = (xy-xy.mean(0)) @ axes[:, -1]
                    near = along[gaps <= .08]
                    self.assertTrue(near.min() < 0 < near.max(), near)
                    tri = np.asarray(p.verts)[p.faces]
                    for a, b, c in tri.mean(1):
                        self.assertGreater(c-support(a, b), -.065)
                support.add(p)

    def test_thin_layers_do_not_pierce_themselves_even_at_l3(self):
        v, f = refine_tops(*from_kitchen(self.burger))
        xyz = v[:, :3].astype("<f4").astype(float)
        _round_positions(xyz, f, 8192)
        diameter = np.ptp(self.burger.parts[0].verts, axis=0)[0]
        offset = 0
        for p in self.burger.parts:
            end = offset+(len(p.verts) if p.smooth else 3*len(p.faces))
            if p.name in ("切达芝士", "卷边生菜"):
                self.assertFalse(_pierced(p), p.name)
                rounded = replace(p, verts=xyz[offset:end]*diameter)
                self.assertFalse(_pierced(rounded), p.name)
            offset = end


if __name__ == "__main__":
    unittest.main()
