"""三盘炒牛肉的实际刀工、挂汁与承托，尺寸为厘米。"""
from collections import Counter
from dataclasses import replace
from functools import cache
from math import hypot
import unittest

import numpy as np

from compact import _round_positions
from noodler import _Surface
from recipes import Recipe, dish
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID, from_kitchen, refine_tops


@cache
def _plate(slug):
    return dish(Recipe("beef_wok", slug, slug))


def _pieces(slug, name):
    return [p for p in _plate(slug).parts if p.name == name]


def _span(p):
    angles = np.linspace(0, np.pi, 60, endpoint=False)
    size = np.ptp(np.asarray(p.verts)[:, :2] @ [np.cos(angles), np.sin(angles)], axis=0)
    return size.max(), size.min()


def _thickness(p):
    # 肉片弯折会变高。按实体积除以上表面在盘面的投影面积，量刀口而非堆叠高度。
    a, b, c = np.asarray(p.verts)[p.faces].transpose(1, 0, 2)
    normals = np.cross(b-a, c-a)
    return (a*normals).sum() / (3*np.maximum(normals[:, 2], 0).sum())


class BeefWok(unittest.TestCase):
    def test_black_pepper_clings_to_thick_strips_between_bell_peppers(self):
        slug = "black_pepper_beef"
        beef = _pieces(slug, "黑椒牛柳条")
        self.assertGreaterEqual(len(beef), 18)
        length, width = np.median([_span(p) for p in beef], axis=0)
        self.assertTrue(4.2 < length < 6.6 and length > width*2.9)
        self.assertGreater(np.median([_thickness(p) for p in beef]), .55)
        red, green, blue = np.median(np.vstack([p.colors for p in beef]), axis=0)
        self.assertTrue(95 < red < 158 and green < 84 and blue < 58)
        self.assertLess(max(p.rough for p in beef), .26)
        flecks = _pieces(slug, "黑椒碎")
        self.assertGreater(len(flecks), 24)
        surface = _Surface()
        for p in beef:
            surface.add(p)
        for p in flecks:
            self.assertLess(_span(p)[0], .26)
            self.assertLess(max(np.mean(p.colors, axis=0)), 70)
            self.assertLess(min(abs(z-surface(x, y)) for x, y, z in p.verts), .10)
        for name, sign in (("青甜椒", 1), ("红甜椒", -1)):
            peppers = _pieces(slug, name)
            self.assertGreaterEqual(len(peppers), 4)
            for p in peppers:
                r, g, _ = np.median(p.colors, axis=0)
                self.assertGreater(sign*(g-r), 33)
                self.assertGreater(_span(p)[0], 3.5)
        self.assertTrue(_pieces(slug, "洋葱瓣"))

    def test_hunan_thin_slices_chilli_rings_and_coriander(self):
        slug = "hunan_beef"
        beef = _pieces(slug, "黄牛肉片")
        self.assertGreater(len(beef), 24)
        length, width = np.median([_span(p) for p in beef], axis=0)
        self.assertTrue(2.6 < length < 4.1 and 1.28 < width < 2.2)
        self.assertTrue(.15 < np.median([_thickness(p) for p in beef]) < .39)
        self.assertGreater(np.median([np.ptp(p.verts, axis=0)[2] for p in beef]), .65)
        red, green, _ = np.median(np.vstack([p.colors for p in beef]), axis=0)
        self.assertGreater(red-green, 66)
        chillies = _pieces(slug, "小米辣圈")
        self.assertGreater(len(chillies), 14)
        for p in chillies:
            self.assertEqual(2*len(p.verts), len(p.faces))  # 刀口贯通
            self.assertLess(_span(p)[0], 1.8)
            r, g, _ = np.asarray(p.colors).T
            self.assertGreater(np.median(r-g), 110)
            self.assertGreater(np.ptp(g), 58)
        self.assertTrue(_pieces(slug, "黄泡椒"))
        stems = _pieces(slug, "香菜梗")
        self.assertGreater(len(stems), 10)
        for p in stems:
            r, g, _ = np.median(p.colors, axis=0)
            self.assertGreater(g-r, 30)
            self.assertGreater(_span(p)[0], 2.)
            self.assertLess(_span(p)[1], .52)
        leaves = _pieces(slug, "香菜叶")
        self.assertGreater(len(leaves), 6)
        self.assertGreater(max(hypot(x, y) for p in leaves for x, y, z in p.verts), 6.)

    def test_scallion_wide_beef_and_slanted_pale_hearts(self):
        beef = _pieces("scallion_beef", "葱爆牛肉片")
        self.assertGreaterEqual(len(beef), 14)
        length, width = np.median([_span(p) for p in beef], axis=0)
        self.assertTrue(4.2 < length < 6.3 and width > 2.1)
        self.assertTrue(.2 < np.median([_thickness(p) for p in beef]) < .48)
        self.assertGreater(np.median([np.ptp(p.verts, axis=0)[2] for p in beef]), .95)
        white = _pieces("scallion_beef", "斜切葱白")
        self.assertGreaterEqual(len(white), 8)
        for p in white:
            xy = np.asarray(p.verts)[:, :2]
            along = (xy-xy.mean(0)) @ np.linalg.eigh(np.cov(xy.T))[1][:, 1]
            r, g, b = np.asarray(p.colors).T
            heart = (r > 215) & (g > 203) & (b > 135)
            # 两端浅色的露芯截面在长轴上都有明显进深，不能竖直切成圆柱。
            for end in (-1, 1):
                face = along[heart & (along*end > 0)]
                self.assertGreater(len(face), 3)
                self.assertGreater(np.ptp(face), .5)
            self.assertGreater(np.ptp(g), 80)
        leaves = _pieces("scallion_beef", "葱青")
        self.assertGreaterEqual(len(leaves), 6)
        for p in leaves:
            r, g, _ = np.median(p.colors, axis=0)
            self.assertGreater(g-r, 38)
            self.assertGreater(_span(p)[1], .85)

    def test_solid_cuts_do_not_pierce_their_own_skin(self):
        for slug in ("black_pepper_beef", "hunan_beef", "scallion_beef"):
            with self.subTest(slug=slug):
                for i, p in enumerate(_plate(slug).parts):
                    if p.name.split(" · ")[0] not in RIGID:
                        self.assertFalse(_pierced(p), (i, p.name))

    def test_solid_cuts_stay_clear_after_mobile_rounding(self):
        for slug in ("black_pepper_beef", "hunan_beef", "scallion_beef"):
            k = _plate(slug)
            # 先量化整盘再取回各部件。倾斜刀口的三角扇在原模上共面，取整后可能折回。
            v, f = refine_tops(*from_kitchen(k))
            xyz = v[:, :3].astype("<f4").astype(float)
            _round_positions(xyz, f, 8192)
            xyz *= np.ptp(k.parts[0].verts, axis=0)[0]
            offset = 0
            for i, p in enumerate(k.parts):
                count = len(p.verts) if p.smooth else 3*len(p.faces)
                if p.name.split(" · ")[0] not in RIGID:
                    with self.subTest(slug=slug, part=i, name=p.name):
                        rounded = replace(p, verts=xyz[offset:offset+count])
                        self.assertFalse(_pierced(rounded))
                offset += count

    def test_food_is_closed_supported_and_clears_the_inner_rim_at_landing(self):
        for slug in ("black_pepper_beef", "hunan_beef", "scallion_beef"):
            with self.subTest(slug=slug):
                k = _plate(slug)
                china, = _pieces(slug, "青釉 · 碟")
                flat = max(hypot(x, y) for x, y, z in china.verts if z == 0)*np.cos(np.pi/64)
                travel = np.ptp(china.verts, axis=0)[0]*hypot(.014, .0105)
                pool, = (p for p in k.parts if p.name.startswith("酱汁底 · "))
                self.assertIn(pool.name.split(" · ")[0], RIGID)
                self.assertAlmostEqual(min(z for x, y, z in pool.verts), 0.)
                self.assertTrue(.025 < max(z for x, y, z in pool.verts) < .1)
                self.assertLess(max(hypot(x, y) for x, y, z in pool.verts), flat)
                self.assertLess(pool.rough, .25)
                support = _Surface()
                solids = k.parts[k.parts.index(pool)+1:]
                points = np.vstack([p.verts for p in solids])
                self.assertAlmostEqual(points[:, 2].min(), 0.)
                self.assertTrue(2.5 < points[:, 2].max() < 6.5)
                self.assertGreater(np.ptp(points[:, :2], axis=0).min(), 12.)
                self.assertLess(np.linalg.norm(points[:, :2], axis=1).max()+travel, flat)
                for p in solids:
                    self.assertNotIn(p.name.split(" · ")[0], RIGID)
                    edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                    self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                    # 固体同向滑动，不能拿固定的汁滩充当支点。
                    gap = min(z-max(0., support(x, y)) for x, y, z in p.verts)
                    self.assertTrue(-.08 < gap < .03, (p.name, gap))
                    support.add(p)


if __name__ == "__main__":
    unittest.main()
