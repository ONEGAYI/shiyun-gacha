"""在实模上区分炒蛋和滑蛋，并检查三种蔬菜的刀口及出锅后的露出量。"""
from collections import Counter
from functools import cache
from math import cos, hypot, pi
import unittest

import numpy as np

from noodler import _Surface
from recipes import Recipe, dish
from test_wok_favorites_real import _has_fold, _pierced
from tray_mesh import RIGID


@cache
def _plate(slug):
    return dish(Recipe("egg_wok", slug, slug))


def _cuts(slug, name):
    return [p for p in _plate(slug).parts if p.name == name]


def _axes(p):
    xy = np.asarray(p.verts)[:, :2]
    _, axes = np.linalg.eigh(np.cov(xy.T))
    across, along = ((xy-xy.mean(0)) @ axes).T
    return along, across


def _area(p):
    a, b, c = np.asarray(p.verts)[p.faces].transpose(1, 0, 2)
    return np.maximum(np.cross(b-a, c-a)[:, 2], 0).sum()/2


class EggWok(unittest.TestCase):
    def test_all_cuts_are_solid_supported_and_clear_of_the_lip(self):
        for slug in ("shrimp_eggs", "pepper_eggs", "chive_eggs", "bitter_melon_eggs"):
            with self.subTest(slug=slug):
                k = _plate(slug)
                plate, = _cuts(slug, "青釉 · 碟")
                rim = max(hypot(x, y) for x, y, z in plate.verts if z == 0.)
                # 青釉碟平底按正 64 边形算；落定时所有菜料相对碟子一起移动。
                reach = rim*cos(pi/64) - np.ptp(plate.verts, axis=0)[0]*hypot(.014, .0105)
                top = _Surface()
                for p in k.parts[4:]:
                    self.assertNotIn(p.name.split("·")[0].strip(), RIGID)
                    self.assertLess(max(hypot(x, y) for x, y, _ in p.verts), reach)
                    self.assertGreaterEqual(min(z for _, _, z in p.verts), -1e-6)
                    gap = min(z-max(0., top(x, y)) for x, y, z in p.verts)
                    self.assertTrue(-.115 <= gap <= .02, (p.name, gap))
                    top.add(p)
                    edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                    self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                    a, b, c = np.asarray(p.verts)[p.faces].transpose(1, 0, 2)
                    self.assertGreater((np.cross(a, b)*c).sum(), 0., p.name)

    def test_folds_and_hollow_pepper_walls_do_not_pierce_themselves(self):
        for slug in ("shrimp_eggs", "pepper_eggs", "chive_eggs", "bitter_melon_eggs"):
            with self.subTest(slug=slug):
                for p in _plate(slug).parts[4:]:
                    self.assertFalse(_pierced(p), p.name)

    def test_main_ingredients_remain_visible_between_eggs(self):
        # 从上方每四毫米量一次露出的真表面，埋在鸡蛋下面的菜不计。
        for slug, names, low, high in (
            ("shrimp_eggs", ("虾仁",), .18, .53),
            ("pepper_eggs", ("青椒片",), .3, .69),
            ("chive_eggs", ("韭叶", "韭梗"), .35, .72),
            ("bitter_melon_eggs", ("苦瓜片",), .45, .76),
        ):
            with self.subTest(slug=slug):
                main, other = _Surface(), _Surface()
                for p in _plate(slug).parts[4:]:
                    (main if p.name in names else other).add(p)
                seen = []
                centre = []
                for x in range(-19, 20):
                    for y in range(-19, 20):
                        a, b = main(.4*x, .4*y), other(.4*x, .4*y)
                        if hypot(x, y)*.4 < 5:
                            centre.append(max(a, b) > 0)
                        if max(a, b) > 0:
                            seen.append(a > b)
                self.assertGreater(len(seen)*.16, 109.)
                self.assertGreater(np.mean(centre), .96)
                self.assertTrue(low < np.mean(seen) < high, np.mean(seen))

    def test_silky_folds_are_broader_glossier_and_not_browned(self):
        folds = _cuts("shrimp_eggs", "滑蛋褶")
        self.assertGreaterEqual(len(folds), 9)
        self.assertGreater(sum(map(_has_fold, folds)), .72*len(folds))
        self.assertGreater(min(c[0] for p in folds for c in p.colors), 240)
        for slug in ("pepper_eggs", "chive_eggs", "bitter_melon_eggs"):
            with self.subTest(slug=slug):
                eggs = _cuts(slug, "炒蛋块")
                self.assertGreaterEqual(len(eggs), 12)
                self.assertGreater(np.median([_area(p) for p in folds]),
                                   1.4*np.median([_area(p) for p in eggs]))
                self.assertLess(max(p.rough for p in folds), min(p.rough for p in eggs))
                r, g, b = np.concatenate([p.colors for p in eggs]).T
                self.assertGreater(np.mean((r > 236) & (g > 167) & (b < 143)), .58)
                self.assertGreater(np.mean((r < 233) & (g < 153)), .02)

    def test_pink_prawn_curls_keep_an_open_belly_and_coral_bands(self):
        shrimp = _cuts("shrimp_eggs", "虾仁")
        self.assertGreaterEqual(len(shrimp), 7)
        self.assertGreater(len(_cuts("shrimp_eggs", "葱花")), 4)
        for p in shrimp:
            along, across = _axes(p)
            self.assertTrue(2.5 < np.ptp(along) < 4.8)
            self.assertLess(_area(p), .69*np.ptp(along)*np.ptp(across))
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.mean((r > 230) & (g > 177) & (b > 140)), .28)
            self.assertGreater(np.mean((r > 203) & (g < 145) & (b < 99)), .05)

    def test_green_pepper_has_broad_curled_skin_and_a_pale_inner_wall(self):
        peppers = _cuts("pepper_eggs", "青椒片")
        self.assertGreater(len(peppers), 18)
        for p in peppers:
            along, across = _axes(p)
            self.assertGreater(np.ptp(along), 2.)
            self.assertGreater(np.ptp(across), .84)
            self.assertGreater(np.ptp(p.verts, axis=0)[2], .42)
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.mean((g-r > 47) & (g-b > 54)), .32)
            self.assertGreater(np.mean((r > 135) & (g > 165)), .10)

    def test_chives_are_thin_dark_blades_mixed_with_bright_stalks(self):
        leaves, stalks = (_cuts("chive_eggs", name) for name in ("韭叶", "韭梗"))
        self.assertGreater(len(leaves), 48)
        self.assertTrue(6 < len(stalks) < .42*len(leaves))
        for p in leaves+stalks:
            along, across = _axes(p)
            self.assertTrue(2.5 < np.ptp(along) < 6.5)
            self.assertGreater(np.ptp(along), 3.2*np.ptp(across))
        leaf = np.median(np.concatenate([p.colors for p in leaves]), axis=0)
        stem = np.median(np.concatenate([p.colors for p in stalks]), axis=0)
        self.assertGreater(leaf[1], 2*leaf[0])
        self.assertGreater(stem[1]-leaf[1], 38)

    def test_bitter_melon_has_a_scooped_centre_and_a_wavy_rind(self):
        pieces = _cuts("bitter_melon_eggs", "苦瓜片")
        self.assertGreater(len(pieces), 24)
        for p in pieces:
            along, across = _axes(p)
            span = np.ptp(along)
            self.assertTrue(2.8 < span < 5.3)
            middle = across[abs(along) < .12*span]
            tips = across[abs(along) > .4*span]
            self.assertGreater(abs(middle.mean()-tips.mean()), .13*span)
            r, g, _ = np.asarray(p.colors).T
            self.assertGreater(np.mean((r > 165) & (g > 198)), .18)
            # 只取深绿皮，沿刀口读外弧；不能用光滑的青椒半圈代替苦瓜。
            skin = (r < 135) & (abs(along) < .48*span)
            x, y = along[skin], across[skin]-tips.mean()
            if y.mean() < 0:
                y = -y
            radius = np.hypot(x, y)[np.argsort(np.arctan2(y, x))]
            step = np.diff(radius)
            self.assertGreaterEqual(min(sum(step > .14), sum(step < -.14)), 3)


if __name__ == "__main__":
    unittest.main()
