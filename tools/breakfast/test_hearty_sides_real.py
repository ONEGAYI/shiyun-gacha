"""从成菜的网格量刀工、火候与落点，单位为厘米。"""
from collections import Counter
from math import hypot
import unittest

import numpy as np

from hearty_sides import di_san_xian, dry_fried_beans, homestyle_tofu
from kitchen import Kitchen
from noodler import _Surface
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID


def _size(piece):
    a, b, c = np.asarray(piece.verts)[piece.faces].transpose(1, 0, 2)
    normals = np.cross(b-a, c-a)
    return np.maximum(0., normals[:, 2]).sum()/2, (a*normals).sum()/6


def _axes(piece):
    xy = np.asarray(piece.verts)[:, :2]
    _, basis = np.linalg.eigh(np.cov(xy.T))
    return ((xy-xy.mean(0)) @ basis).T


class HeartySides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.food = {}
        for build in (homestyle_tofu, di_san_xian, dry_fried_beans):
            k = Kitchen()
            build(k)
            k.validate()
            cls.food[build] = k.parts

    def test_each_solid_has_no_pierced_faces(self):
        # 单个食材封闭也可能在弯曲刀口、油煎的皱面处反折自穿。
        for build, parts in self.food.items():
            with self.subTest(dish=build.__name__):
                crossings = [(i, p.name) for i, p in enumerate(parts)
                             if p.name.split("·")[0].strip() not in RIGID and _pierced(p)]
                self.assertEqual(crossings, [])

    def test_solids_are_closed_and_sit_on_the_plate_or_other_cuts(self):
        for build, parts in self.food.items():
            with self.subTest(dish=build.__name__):
                china = Kitchen()
                china.plate()
                self.assertEqual([p.name for p in parts[:len(china.parts)]],
                                 [p.name for p in china.parts])
                radius = max(x for x, _, _ in parts[0].verts)
                slide = 2*radius*hypot(.014, .0105)
                surface = _Surface()
                for p in parts[len(china.parts):]:
                    fixed = p.name.split("·")[0].strip() in RIGID
                    self.assertEqual(fixed, p.name.startswith("酱汁底 · "), p.name)
                    reach = max(hypot(x, y) for x, y, _ in p.verts)
                    # 平底到 0.78 倍半径，给落定时向任意方向的滑移留出余量。
                    self.assertLess(reach + (0 if fixed else slide),
                                    .78*radius*np.cos(np.pi/64), p.name)
                    self.assertGreaterEqual(min(z for _, _, z in p.verts), -1e-6, p.name)
                    if fixed:
                        self.assertAlmostEqual(min(z for _, _, z in p.verts), 0.)
                        self.assertLess(max(z for _, _, z in p.verts), .09)
                        continue
                    edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                    self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                    self.assertGreater(_size(p)[1], 0., p.name)
                    # 不以静止的薄芡作支点；滑开后，固体仍须接触瓷底或下面的菜。
                    gap = min(z-max(0., surface(x, y)) for x, y, z in p.verts)
                    self.assertTrue(-.09 <= gap <= .02, (p.name, gap))
                    surface.add(p)

    def test_fried_tofu_has_triangular_golden_faces_and_pale_sides(self):
        parts = self.food[homestyle_tofu]
        slices = [p for p in parts if p.name == "三角煎豆腐"]
        self.assertGreaterEqual(len(slices), 10)
        for p in slices:
            width, length = _axes(p)
            area, volume = _size(p)
            self.assertGreater(np.ptp(length), 3.8)
            # 三角的长边与尖角围出约半个外接矩形，不能退成方丁。
            self.assertTrue(.43 < area/(np.ptp(width)*np.ptp(length)) < .69)
            self.assertTrue(.63 < volume/area < 1.25)
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.mean((r > 215) & (g > 161) & (b > 86)), .08)
            self.assertGreater(np.mean((r-g > 78) & (g < 116)), .12)
        self.assertTrue({"卷边木耳", "青椒片", "红椒片", "酱汁底 · 豆瓣芡"} <= {p.name for p in parts})

    def test_wood_ear_tips_cannot_break_through_pepper_skin(self):
        # 从木耳一侧反查，椒片的顶点可能恰好分落在耳尖两边。
        probes = []
        for i, part in enumerate(self.food[homestyle_tofu]):
            if part.name == "卷边木耳":
                probes.extend(part.verts)
                probes.extend(np.asarray(part.verts)[part.faces].mean(axis=1).tolist())
            elif part.name in ("青椒片", "红椒片"):
                skin = _Surface()
                skin.add(part)
                with self.subTest(pepper=i):
                    overhang = [z-h for x, y, z in probes if (h := skin(x, y)) >= 0.]
                    self.assertLessEqual(max(overhang, default=0.), 0.)

    def test_food_spreads_over_the_plate_not_a_tower(self):
        for build, parts in self.food.items():
            with self.subTest(dish=build.__name__):
                solids = [p for p in parts if p.name.split("·")[0].strip() not in RIGID]
                x, y, z = np.concatenate([p.verts for p in solids]).T
                self.assertGreater(min(np.ptp(x), np.ptp(y)), 13.5)
                self.assertLess(z.max(), .39*min(np.ptp(x), np.ptp(y)))

    def test_three_fresh_vegetables_keep_their_distinct_cuts(self):
        parts = self.food[di_san_xian]
        for name in ("滚刀土豆", "带皮茄块", "青椒片"):
            with self.subTest(cut=name):
                cuts = [p for p in parts if p.name == name]
                self.assertGreaterEqual(len(cuts), 7)
                for p in cuts:
                    area, volume = _size(p)
                    r, g, b = np.asarray(p.colors).T
                    self.assertLess(p.rough, .32)
                    if name == "青椒片":
                        self.assertLess(volume/area, .62)
                        self.assertGreater(np.median(g-r), 37.)
                        self.assertGreater(np.ptp(_axes(p)[0]), 1.22)
                    else:
                        self.assertGreater(volume/area, .83)
                        self.assertGreater(volume, 3.)
                        if name == "带皮茄块":
                            self.assertGreater(np.mean((b > g+15) & (r < 124)), .12)
                            self.assertGreater(np.mean((r > 166) & (g > b+32)), .26)
                        else:
                            self.assertGreater(np.median(r), 194.)
                            self.assertGreater(np.median(g-b), 72.)

    def test_green_beans_bend_and_blister_with_dry_pork_and_chillies(self):
        parts = self.food[dry_fried_beans]
        beans = [p for p in parts if p.name == "干煸四季豆"]
        self.assertGreaterEqual(len(beans), 32)
        bends, ripples = [], []
        for p in beans:
            across, along = _axes(p)
            length = np.ptp(along)
            self.assertTrue(4.2 < length < 11.)
            self.assertTrue(.24 < _size(p)[1]/length < .89)
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.mean((g > r+16) & (g > b+40)), .50)
            self.assertGreater(np.mean((r > g) & (g < 120)), .015)
            # 在长轴中段量弯曲和外皮收缩，不把斜切口当成褶皱。
            bands = np.array_split(across[np.argsort(along)], 8)
            bends.append(abs(across.mean()-(bands[0].mean()+bands[-1].mean())/2))
            ripples.append(np.ptp([np.ptp(b) for b in bands[1:-1]]))
        self.assertGreater(np.median(bends), .23)
        self.assertGreater(np.median(ripples), .09)
        self.assertGreaterEqual(sum(p.name == "干辣椒段" for p in parts), 6)
        self.assertGreater(sum(p.name == "猪肉末" for p in parts), len(beans))
        self.assertFalse(any(p.name.startswith("酱汁底") for p in parts))


if __name__ == "__main__":
    unittest.main()
