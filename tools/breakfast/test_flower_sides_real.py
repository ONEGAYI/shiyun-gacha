"""从实模量清炒、扒菜和干锅的花冠、刀口、承托与惯性余量（厘米）。"""
from collections import Counter
from math import hypot
import unittest

import numpy as np

from flower_sides import dry_pot_cauliflower, shiitake_bok_choy, stir_fried_broccoli
from kitchen import Kitchen
from noodler import _Surface
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID


def _pieces(k):
    """梗与枝、蕾，菜心与外叶，以及椒与籽各自整体落下。"""
    pieces = []
    for p in k.parts:
        if p.name.split("·")[0].strip() in RIGID:
            continue
        if p.name in ("分枝", "花蕾", "外叶", "根切面", "椒籽"):
            pieces[-1].append(p)
        else:
            pieces.append([p])
    return pieces


def _named(k, name):
    return [p for p in k.parts if p.name == name]


def _span(points):
    _, axes = np.linalg.eigh(np.cov(np.array(points).T))
    return np.ptp(np.array(points) @ axes, axis=0)


class FlowerSides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.green, cls.choy, cls.golden = Kitchen(), Kitchen(), Kitchen()
        for recipe, k in ((stir_fried_broccoli, cls.green), (shiitake_bok_choy, cls.choy),
                          (dry_pot_cauliflower, cls.golden)):
            recipe(k)
            k.validate()

    def test_solid_cuts_have_no_holes_and_clear_the_rim_while_sliding(self):
        for k in (self.green, self.choy, self.golden):
            xyz = np.asarray(k.parts[0].verts)
            floor = np.linalg.norm(xyz[xyz[:, 2] == 0, :2], axis=1).max()
            diameter = max(np.ptp(np.vstack([p.verts for p in k.parts]), axis=0))
            slide = diameter*hypot(.014, .0105)
            food = [p for group in _pieces(k) for p in group]
            points = np.vstack([p.verts for p in food])
            radius = np.linalg.norm(points[:, :2], axis=1).max()
            self.assertGreater(radius, .8*floor)
            self.assertLess(radius+slide, .998*floor)
            self.assertAlmostEqual(points[:, 2].min(), 0.)
            for p in food:
                edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)

    def test_each_piece_rests_on_the_pan_or_earlier_food(self):
        for k in (self.green, self.choy, self.golden):
            top = _Surface()
            for group in _pieces(k):
                gap = min(z-max(0., top(x, y)) for p in group for x, y, z in p.verts)
                self.assertTrue(-.14 <= gap <= .02, (group[0].name, gap))
                for p in group:
                    top.add(p)

    def test_florets_branch_out_into_attached_crowns(self):
        for k in (self.green, self.golden):
            cuts = [g for g in _pieces(k) if g[0].name == "花梗"]
            self.assertGreaterEqual(len(cuts), 13)
            for stem, *tips in cuts:
                branches = [p for p in tips if p.name == "分枝"]
                crowns = [p for p in tips if p.name == "花蕾"]
                self.assertGreaterEqual(len(branches), 3)
                self.assertEqual(len(branches), len(crowns))
                self.assertGreater(_span(stem.verts)[-1], 1.1)
                for twig, bud in zip(branches, crowns):
                    for other in (stem, bud):
                        delta = np.asarray(twig.verts)[:, None] - other.verts
                        self.assertLess(np.linalg.norm(delta, axis=2).min(), .32)
                self.assertGreater(_span(np.vstack([p.verts for p in crowns]))[-1], 2.)

    def test_broccoli_has_compact_dark_tips_with_scattered_garlic(self):
        sprouts = np.vstack([p.colors for p in _named(self.green, "花蕾")])
        stalks = np.vstack([p.colors for p in _named(self.green, "花梗")])
        self.assertGreater(np.median(sprouts[:, 1]-sprouts[:, 0]), 48.)
        self.assertGreater(np.median(stalks[:, 1])-np.median(sprouts[:, 1]), 46.)
        garlic = _named(self.green, "蒜末")
        self.assertGreater(len(garlic), 16)
        self.assertLess(max(_span(p.verts)[-1] for p in garlic), .75)
        self.assertGreater(np.median(np.vstack([p.colors for p in garlic])[:, 1]), 192.)

    def test_florets_fill_the_well_without_piling_up_on_one_side(self):
        # 从盘心向外量至 7.75 厘米。花冠各自占地，重叠在一起不能重复计算。
        sample = [(x/4, y/4) for x in range(-31, 32) for y in range(-31, 32)
                  if hypot(x, y) < 31]
        for k, coverage in ((self.green, .57), (self.golden, .34)):
            with self.subTest(crown=coverage):
                tips, meal = _Surface(), _Surface()
                for group in _pieces(k):
                    for p in group:
                        meal.add(p)
                        if p.name == "花蕾":
                            tips.add(p)
                self.assertGreater(np.mean([tips(x, y) > 0 for x, y in sample]), coverage)
                self.assertGreater(np.mean([meal(x, y) > 0 for x, y in sample]), .75)
                self.assertLess(k.summary()["max"][2], 7.)

    def test_choy_has_bulbous_bases_outside_and_dark_leaves_under_caps(self):
        hearts = _named(self.choy, "菜心")
        self.assertGreaterEqual(len(hearts), 9)
        self.assertGreaterEqual(len(_named(self.choy, "外叶")), len(hearts))
        roots = _named(self.choy, "根切面")
        self.assertEqual(len(roots), len(hearts))
        for root in roots:
            self.assertGreater(np.linalg.norm(np.mean(root.verts, axis=0)[:2]), 7.)
            self.assertGreater(np.median(root.colors, axis=0)[1], 211.)
        for heart in hearts:
            verts = np.asarray(heart.verts)
            radius = np.linalg.norm(verts[:, :2], axis=1)
            stem, leaf = radius > 6., radius < 4.
            self.assertGreater(np.ptp(verts[stem, 2]), .7)
            green = np.asarray(heart.colors)[:, 1]
            self.assertGreater(np.median(green[stem])-np.median(green[leaf]), 54.)
        caps, slices = _named(self.choy, "香菇帽"), _named(self.choy, "香菇厚片")
        self.assertGreaterEqual(len(caps), 4)
        self.assertGreaterEqual(len(slices), 3)
        for p in caps+slices:
            self.assertLess(np.linalg.norm(np.mean(p.verts, axis=0)[:2]), 4.5)
            self.assertLess(p.rough, .27)
            r, g, _ = np.asarray(p.colors).T
            self.assertGreater(np.median(r-g), 28.)
            self.assertGreater(np.ptp(g), 75.)
        for p in slices:
            self.assertGreater(_span(p.verts)[-1], 2.1*_span(p.verts)[0])
        sauce, = [p for p in self.choy.parts if p.name.startswith("酱汁底 · ")]
        self.assertLess(max(z for x, y, z in sauce.verts), .15)

    def test_dry_pot_has_finer_longer_branches_and_toasted_edges(self):
        def length(k):
            return np.median([_span(p.verts)[-1] for p in _named(k, "分枝")])

        self.assertGreater(length(self.golden), 1.22*length(self.green))
        r, g, b = np.vstack([p.colors for p in _named(self.golden, "花蕾")]).T
        self.assertGreater(np.median(r-g), 34.)
        self.assertGreater(np.median(g-b), 52.)
        self.assertGreater(np.mean((g < 110) & (r < 190)), .05)
        self.assertGreater(np.mean((g > 172) & (r > 227)), .22)
        for name in ("煸五花", "干辣椒段", "青蒜叶"):
            self.assertGreaterEqual(len(_named(self.golden, name)), 4)
        self.assertEqual(len(_named(self.golden, "青釉 · 锅耳")), 2)
        self.assertFalse(any(p.name.startswith("酱汁底") for p in self.golden.parts))

    def test_belly_curls_without_its_skin_crossing_the_lean_meat(self):
        for piece in _named(self.golden, "煸五花"):
            self.assertFalse(_pierced(piece))
            green = np.asarray(piece.colors)[:, 1]
            self.assertGreater(np.mean(green > 151.), .08)
            self.assertGreater(np.mean(green < 96.), .15)


if __name__ == "__main__":
    unittest.main()
