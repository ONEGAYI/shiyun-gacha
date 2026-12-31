"""在成盘网格上切剖面，检查冷面片、夹馅和上层切段的承托。单位为厘米。"""

from collections import Counter
from itertools import product
import unittest

import numpy as np

from kao_leng_mian import kao_leng_mian
from kitchen import Kitchen


def _probe(part):
    """竖针穿过的各张表皮；落在网格共边只记一次。"""
    a, b, c = np.asarray(part.verts)[part.faces].transpose(1, 2, 0)
    dx, dy, dz = b - a
    ex, ey, ez = c - a
    det = dx*ey - dy*ex
    det[abs(det) < 1e-10] = np.nan

    def heights(x, y):
        u = ((x-a[0])*ey - (y-a[1])*ex) / det
        v = ((y-a[1])*dx - (x-a[0])*dy) / det
        inside = (u >= -1e-8) & (v >= -1e-8) & (u+v <= 1+1e-8)
        return np.unique((a[2] + u*dz + v*ez)[inside].round(5))

    return heights


class KaoLengMian(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k = Kitchen()
        kao_leng_mian(k)
        k.validate()
        plate = Kitchen()
        plate.plate()
        cls.food = k.parts[len(plate.parts):]
        cls.sheets = [p for p in cls.food if p.name == "酱烤冷面片"]
        cls.base = [s for s in cls.sheets if min(z for _, _, z in s.verts) < 1e-6]

    def test_sliced_sheets_fold_over_themselves(self):
        self.assertGreaterEqual(len(self.sheets), 5)
        for sheet in self.sheets:
            pts = np.array(sheet.verts)
            self.assertGreater(max(np.ptp(pts[:, :2], axis=0)), 3.6)
            self.assertLess(np.ptp(pts[:, 2]), 3.)
            probe = _probe(sheet)
            x, y = (pts[:, :2].max(0) + pts[:, :2].min(0)) / 2
            cuts = [probe(x+i, y+j) for i, j in product((-.55, 0, .55), repeat=2)]
            # 面卷中心有底皮、夹层、顶皮；偏一侧还能穿过翻回来的搭口。
            self.assertTrue(all(len(h) >= 4 and h[2]-h[1] > 1. for h in cuts))
            self.assertTrue(any(len(h) >= 6 for h in cuts))

    def test_egg_and_sausage_are_wrapped_inside_each_cut(self):
        eggs = [p for p in self.food if p.name == "摊鸡蛋"]
        sausages = [p for p in self.food if p.name == "烤肠"]
        self.assertEqual(len(eggs), len(self.sheets))
        self.assertEqual(len(sausages), len(self.sheets))
        for sheet, egg, sausage in zip(self.sheets, eggs, sausages):
            x, y, _ = np.mean(sausage.verts, axis=0)
            skin, lining, meat = [_probe(part)(x, y) for part in (sheet, egg, sausage)]
            self.assertGreaterEqual(len(skin), 4)
            self.assertGreaterEqual(len(lining), 4)
            self.assertEqual(len(meat), 2)
            self.assertGreater(meat[1]-meat[0], .7)
            self.assertTrue(skin[0] < lining[0] < meat[0] < meat[1] < lining[-1] < skin[-1])

    def test_pressed_rolls_keep_patches_of_egg_on_the_griddle_side(self):
        for sheet in self.base:
            pts = np.asarray(sheet.verts)
            self.assertLess(pts[:, 2].max(), 2.4)
            top = np.asarray(sheet.colors)[pts[:, 2] > .8*pts[:, 2].max()]
            # 上面仍有蛋白和蛋黄露出来，不能让一层深色酱盖满。
            self.assertGreater(np.count_nonzero(top[:, 1] > 195), 5)

    def test_slices_rest_on_the_plate_or_on_another_roll(self):
        food = np.array([p for part in self.food for p in part.verts])
        self.assertAlmostEqual(food[:, 2].min(), 0., places=5)
        self.assertLess(np.linalg.norm(food[food[:, 2] < .1, :2], axis=1).max(), 7.8)
        self.assertGreaterEqual(len(self.base), 3)
        self.assertLess(len(self.base), len(self.sheets))
        probes = [_probe(p) for p in self.base]
        for sheet in self.sheets:
            points = np.array(sheet.verts)
            if sheet in self.base:
                foot = points[points[:, 2] < 1e-6, :2]
                self.assertGreater(np.ptp(foot, axis=0).min(), 1.)
            else:
                bottom = points[points[:, 2] < points[:, 2].min()+.75]
                gaps = [z-h[-1] for x, y, z in bottom for probe in probes
                        if len(h := probe(x, y))]
                self.assertTrue(gaps)
                self.assertLess(abs(min(gaps)), .05)

    def test_oily_glaze_has_both_seared_and_golden_areas(self):
        for sheet in self.sheets:
            self.assertLess(sheet.rough, .4)
            red, green, _ = np.asarray(sheet.colors).T
            self.assertGreater(np.count_nonzero((red < 160) & (green < 70)), 10)
            self.assertGreater(np.count_nonzero((red > 220) & (green > 140)), 10)
        self.assertTrue({"洋葱", "葱花"}.issubset(p.name for p in self.food))

    def test_no_holes_at_the_cut_or_fold(self):
        for part in self.food:
            edges = Counter((a, b) for f in part.faces for a, b in zip(f, f[1:]+f[:1]))
            self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), part.name)


if __name__ == "__main__":
    unittest.main()
