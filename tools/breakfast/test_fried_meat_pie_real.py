"""用实际半张饼的曲面检查包边、肉馅和落盘；长度单位为厘米。"""
import unittest

import numpy as np

from fried_meat_pie import fried_meat_pie
from kitchen import Kitchen
from tray_mesh import RIGID


def _cut_frame(part):
    # 以断口的浅色面瓤拟合刀口方向，不绑定摆盘角度和网格行数。
    xy = np.asarray(part.verts)[:, :2]
    r, g, b = np.asarray(part.colors).T
    dough = xy[(r > 224) & (g > 190) & (b > 132)]
    _, axes = np.linalg.eigh(np.cov(dough.T))
    inward = axes[:, 0]
    center = (dough.min(0) + dough.max(0)) / 2
    if (xy.mean(0) - center) @ inward < 0:
        inward = -inward
    return (xy-center) @ axes[:, 1], (xy-center) @ inward, inward


class FriedMeatPie(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k = Kitchen()
        fried_meat_pie(k)
        k.validate()
        cls.plate = next(p for p in k.parts if p.name == "青釉 · 碟")
        cls.pieces = [p for p in k.parts if p.name.split("·")[0].strip() not in RIGID]

    def test_two_closed_halves_not_separate_buns_and_patties(self):
        self.assertEqual(len(self.pieces), 2)
        for p in self.pieces:
            xyz, f = np.asarray(p.verts), np.asarray(p.faces)
            a, b = f.ravel(), np.roll(f, 1, axis=1).ravel()
            edges = a*len(xyz)+b
            self.assertEqual(np.unique(edges).size, edges.size)
            np.testing.assert_array_equal(np.sort(edges), np.sort(b*len(xyz)+a))
            self.assertEqual(len(xyz) - len(f)//2, 2)
            u, v, w = xyz[f].transpose(1, 0, 2)
            self.assertGreater((u*np.cross(v, w)).sum()/6, 75.)

    def test_staggered_slices_rest_clear_of_each_other_and_plate_rim(self):
        a, b = sorted(self.pieces, key=lambda p: np.mean(p.verts, axis=0)[1])
        normals = [_cut_frame(p)[2] for p in (a, b)]
        self.assertLess(normals[0] @ normals[1], .96)
        for n in normals:
            self.assertGreater(n @ [-.11, 1.], .45)  # 断口朝前
        front, back = (np.asarray(p.verts)[:, :2] for p in (a, b))
        self.assertGreater(max((back@n).min()-(front@n).max() for n in normals), 0.)

        radius = max(x for x, _, _ in self.plate.verts)
        # 取内壁的上半支，64 边形弦心比圆弧稍近；再预留最大惯性滑移。
        profile = sorted((x, z) for x, y, z in self.plate.verts
                         if abs(y) < 1e-6 and 0 <= x < .98*radius and z >= 0)
        r, h = np.asarray(profile).T
        for p in self.pieces:
            x, y, z = np.asarray(p.verts).T
            self.assertGreater(np.ptp(x[z < .01]), 4.)
            reach = np.hypot(x, y) + .035*radius
            self.assertLess(reach.max(), r.max())
            self.assertTrue((z >= np.interp(reach, r*np.cos(np.pi/64), h)-1e-6).all())

    def test_pale_crumb_surrounds_a_thick_uneven_minced_filling(self):
        for p in self.pieces:
            x, y, inward = _cut_frame(p)
            z = np.asarray(p.verts)[:, 2]
            r, g, b = np.asarray(p.colors).T
            crumb = (r > 224) & (g > 190) & (b > 132)
            meat = (r < 224) & (r > g+28) & (g < 139) & (b > 37) & (y < .75)
            # 左右两端的面皮要连起来；中间五处都能从浅色下皮经过肉末再到上皮。
            for side in (-1, 1):
                seam = crumb & (side*x > 4.6)
                self.assertGreater(np.ptp(z[seam]), 1.)
            for center in (-3.6, -1.8, 0., 1.8, 3.6):
                strip = abs(x-center) < .38
                filling = strip & meat
                wrapper = strip & crumb
                self.assertGreater(np.ptp(z[filling]), 1.)
                self.assertLess(z[wrapper].min(), z[filling].min()-.1)
                self.assertGreater(z[wrapper].max(), z[filling].max()+.1)
                self.assertGreater(np.ptp(r[filling]), 55.)
            # 消去整体刀口斜率后仍有凸起，不能在平面上仅用颜色点出肉末。
            depth = y[meat] - np.polyval(np.polyfit(z[meat], y[meat], 1), z[meat])
            self.assertGreater(np.ptp(np.percentile(depth, [5, 95])), .12)
            # 刀面内只作前后起伏；肉粒收尖时不得翻折到邻面内侧。
            faces = np.asarray(p.faces)
            a, b, c = np.asarray(p.verts)[faces[meat[faces].any(1)]].transpose(1, 0, 2)
            self.assertTrue((np.cross(b-a, c-a)[:, :2] @ inward < 0).all())

    def test_golden_fried_shell_has_raised_blisters(self):
        for p in self.pieces:
            z = np.asarray(p.verts)[:, 2]
            r, g, b = np.asarray(p.colors).T
            _, y, _ = _cut_frame(p)
            top = (z > 2.35) & (y > .8)
            self.assertGreater(np.mean((r > g+32) & (g > b+50), where=top), .75)
            self.assertGreater(np.ptp(np.percentile(g[top], [5, 95])), 68.)
            # 每个三角形的三条边都要计入邻域。
            a, b = np.asarray(p.faces).ravel(), np.roll(p.faces, 1, axis=1).ravel()
            highest = np.zeros_like(z)
            np.maximum.at(highest, a, z[b])
            mean = np.bincount(a, z[b])/np.bincount(a)
            self.assertGreater(np.count_nonzero(top & (z > highest) & (z > mean+.06)), 16)


if __name__ == "__main__":
    unittest.main()
