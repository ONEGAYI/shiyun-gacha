"""两道炖鸡和水煮鱼：从成形的三角面检查切口、挂汁和端盘间隙。"""
from dataclasses import replace
from math import cos, hypot, pi
from statistics import median
import unittest

import numpy as np

from chicken_pots import chilli_fish, huangmen_chicken, potato_chicken
from kitchen import Kitchen
from noodler import _Surface
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID


def _cut(piece):
    # 上投影面积、体积除以投影得到的平均厚度；不能把鱼片的卷边高度当作片厚。
    a, b, c = np.asarray(piece.verts)[piece.faces].transpose(1, 0, 2)
    area = .5*np.cross(b-a, c-a)[:, 2]
    footprint = area[area > 0].sum()
    return footprint, area @ (a+b+c)[:, 2]/(3*footprint)


class ChickenPots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dishes = {}
        for cook in (huangmen_chicken, potato_chicken, chilli_fish):
            k = Kitchen()
            cook(k)
            k.validate()
            cls.dishes[cook] = k.parts

    def pieces(self, cook, name):
        return [p for p in self.dishes[cook] if p.name == name]

    def test_food_surfaces_do_not_pierce_their_own_cut_or_fold(self):
        for cook, parts in self.dishes.items():
            with self.subTest(dish=cook.__name__):
                crossed = [(i, p.name) for i, p in enumerate(parts)
                           if p.name.split("·")[0].strip() not in RIGID and _pierced(p)]
                self.assertEqual(crossed, [])

    def test_mobile_ingredients_have_support_and_clear_the_rim_at_landing(self):
        for cook, parts in self.dishes.items():
            with self.subTest(dish=cook.__name__):
                soup, = (p for p in parts if p.name.startswith(("酱汁底 · ", "汤底 · ")))
                self.assertIn(soup.name.split()[0], RIGID)
                self.assertLess(soup.rough, .2)
                diameter = np.ptp(np.vstack([p.verts for p in parts]), axis=0)[:2].max()
                slip = diameter*hypot(.014, .0105)
                vessel = parts[0]
                self.assertIn(vessel.name.split()[0], RIGID)
                radius = max(x for x, _, _ in vessel.verts)
                if cook is not potato_chicken:
                    self.assertAlmostEqual(max(hypot(x, y) for x, y, _ in soup.verts),
                                           .922*radius, delta=.06)
                top = _Surface()
                lifted = 0
                for piece in parts:
                    if piece.name.split("·")[0].strip() in RIGID:
                        continue
                    x, y, z = np.asarray(piece.verts).T
                    # 留在浅碟的平底、砂锅的直壁内，鱼碗按斜壁随深度收口。
                    if cook is potato_chicken:
                        clearance = .78*radius
                        self.assertGreaterEqual(z.min(), -1e-6)
                    elif cook is huangmen_chicken:
                        clearance = .88*radius
                        self.assertGreater(z.min(), -2.)
                    else:
                        depth = -min(v[2] for v in vessel.verts)
                        self.assertGreater(z.min(), -.34*depth)
                        clearance = radius*(.922-.064*np.maximum(0, -z)/(.34*depth))
                    margin = clearance*cos(pi/64) - np.hypot(x, y) - slip
                    self.assertGreater(margin.min(), 0, (piece.name, piece.verts[0]))
                    if z.min() > .001:
                        gap = min(c-max(0., top(a, b)) for a, b, c in piece.verts)
                        self.assertLess(gap, .015, (piece.name, piece.verts[0]))
                        lifted += 1
                    top.add(piece)
                self.assertGreater(lifted, 5)

    def test_skin_on_chops_show_browned_folds_and_sawn_bone(self):
        for cook in (huangmen_chicken, potato_chicken):
            with self.subTest(dish=cook.__name__):
                meat = self.pieces(cook, "带皮鸡块")
                self.assertGreaterEqual(len(meat), 9)
                area, thick = zip(*map(_cut, meat))
                self.assertGreater(median(area), 6.)
                self.assertGreater(median(thick), 1.25)
                self.assertLess(max(p.rough for p in meat), .3)
                r, g, b = np.vstack([p.colors for p in meat]).T
                self.assertGreater(median(r-g), 55)
                self.assertGreater(np.ptp(np.percentile(g, [5, 95])), 68)
                # 斩口里一小圈骨色包着暗髓，不能只用整块浅色肌肉代替。
                cuts = 0
                for p in meat:
                    xyz = np.asarray(p.verts)
                    red, green, blue = np.asarray(p.colors).T
                    ring = xyz[(green > 156) & (blue > 87)]
                    if len(ring) > 8:
                        dist = np.linalg.norm(xyz-ring.mean(0), axis=1)
                        cuts += int(np.any((dist < .24) & (red < 130)))
                self.assertGreaterEqual(cuts, 3)

    def test_two_layers_of_chicken_and_a_scatter_of_peppers_not_towers(self):
        plate = self.dishes[potato_chicken]
        self.assertLess(max(z for p in plate for _, _, z in p.verts), 6.5)
        fillets = self.pieces(chilli_fish, "鱼片")
        spices = self.pieces(chilli_fish, "干辣椒")+self.pieces(chilli_fish, "葱段")
        fish_top = max(z for p in fillets for _, _, z in p.verts)
        self.assertLess(max(z for p in spices for _, _, z in p.verts), fish_top+1.2)

    def test_pepper_rings_drape_over_chicken_instead_of_balancing_on_a_single_tip(self):
        top = _Surface()
        for p in self.dishes[huangmen_chicken]:
            if p.name.split("·")[0].strip() in RIGID:
                continue
            if p.name.endswith("椒斜圈"):
                gap = [z-max(0, top(x, y)) for x, y, z in p.verts]
                self.assertLess(median(gap), 1.2, p.name)
            top.add(p)

    def test_dark_casserole_has_scored_mushrooms_and_open_pepper_rings(self):
        pot = self.dishes[huangmen_chicken][0]
        self.assertLess(np.median(pot.colors), 70)
        self.assertEqual(len(self.pieces(huangmen_chicken, "釉碗 · 砂锅耳")), 2)
        caps = self.pieces(huangmen_chicken, "花菇")
        self.assertGreaterEqual(len(caps), 2)
        for cap in caps:
            area, thickness = _cut(cap)
            self.assertGreater(area, 5.)
            self.assertGreater(thickness, .85)
            z = np.asarray(cap.verts)[:, 2]
            green = np.asarray(cap.colors)[:, 1][z > np.median(z)]
            self.assertGreater(np.mean(green < 80), .40)
            self.assertGreater(np.mean(green > 145), .04)
        peppers = self.pieces(huangmen_chicken, "青椒斜圈")
        self.assertGreaterEqual(len(peppers), 3)
        self.assertTrue(self.pieces(huangmen_chicken, "红椒斜圈"))
        for p in peppers:
            # 有内外壁的闭合椒圈，欧拉特征数为零。
            self.assertEqual(2*len(p.verts), len(p.faces))
            self.assertGreater(np.ptp(p.verts, axis=0).max(), 2.45)
            r, g, _ = np.asarray(p.colors).T
            self.assertGreater(median(g-r), 25)

    def test_potato_chunks_are_oblique_golden_wedges_in_reduced_sauce(self):
        self.assertEqual(self.dishes[potato_chicken][0].name, "青釉 · 碟")
        sauce, = (p for p in self.dishes[potato_chicken] if p.name.startswith("酱汁底"))
        self.assertAlmostEqual(min(z for x, y, z in sauce.verts), 0)
        self.assertTrue(.08 < max(z for x, y, z in sauce.verts) < .4)
        wedges = self.pieces(potato_chicken, "滚刀土豆")
        self.assertGreaterEqual(len(wedges), 7)
        area, thick = zip(*map(_cut, wedges))
        self.assertGreater(median(area), 4.)
        self.assertGreater(median(thick), 1.35)
        r, g, b = np.vstack([p.colors for p in wedges]).T
        self.assertGreater(median(g), 125)
        self.assertGreater(median(g-b), 70)
        # 斜刀宽的一端和窄的一端有收分。
        tapered = []
        for p in wedges:
            xy = np.asarray(p.verts)[:, :2]
            _, axes = np.linalg.eigh(np.cov(xy.T))
            x, y = (xy @ axes).T
            widths = [np.ptp(x[t > t.max()-.27*np.ptp(t)]) for t in (y, -y)]
            tapered.append(max(widths)-min(widths))
        self.assertGreater(median(tapered), .22)
        self.assertGreaterEqual(len(self.pieces(potato_chicken, "葱段")), 8)

    def test_chilli_fish_has_thin_pale_curls_in_red_oil_and_sprouts(self):
        soup, = (p for p in self.dishes[chilli_fish] if p.name.startswith("汤底"))
        red, green, _ = np.asarray(soup.colors).T
        self.assertGreater(median(red-green), 94)
        self.assertLess(median(green), 65)
        fish = self.pieces(chilli_fish, "鱼片")
        self.assertGreaterEqual(len(fish), 10)
        area, thick = zip(*map(_cut, fish))
        self.assertGreater(median(area), 8.)
        self.assertTrue(.22 < median(thick) < .61)
        self.assertGreater(median(np.ptp(p.verts, axis=0)[2] for p in fish), 1.)
        # 片边有波浪，不能像薄纸那样在角上竖起高尖。
        for p in fish:
            z = np.asarray(p.verts)[:, 2]
            self.assertLess(z.max()-np.percentile(z, 75), .85)
        rgb = np.vstack([p.colors for p in fish])
        self.assertGreater(np.mean(rgb.min(axis=1) > 184), .35)
        self.assertGreater(np.mean(rgb.max(axis=1) < 130), .02)
        self.assertGreaterEqual(len(self.pieces(chilli_fish, "干辣椒")), 20)
        self.assertGreaterEqual(len(self.pieces(chilli_fish, "花椒")), 24)
        self.assertGreaterEqual(len(self.pieces(chilli_fish, "黄豆芽")), 8)

    def test_sprouts_show_at_the_front_without_piercing_fillets(self):
        parts = self.dishes[chilli_fish]
        front = 0
        for i, sprout in enumerate(parts):
            if sprout.name != "黄豆芽":
                continue
            a = np.asarray(sprout.verts)
            front += int(any(y < -7 and z > .16 for x, y, z in a))
            for j, fillet in enumerate(parts):
                if fillet.name != "鱼片":
                    continue
                b = np.asarray(fillet.verts)
                if np.any(a.max(0) < b.min(0)) or np.any(b.max(0) < a.min(0)):
                    continue
                # 两件各自闭合仍可能互穿；合入同一坐标系，在交叠处做严格边面相交检查。
                pair = replace(sprout, verts=np.vstack((a, b)),
                               faces=np.vstack((sprout.faces, np.asarray(fillet.faces)+len(a))))
                with self.subTest(sprout=i, fillet=j):
                    self.assertFalse(_pierced(pair))
        self.assertGreaterEqual(front, 3)


if __name__ == "__main__":
    unittest.main()
