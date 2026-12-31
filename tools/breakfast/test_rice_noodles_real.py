"""炒粉实模：从网格量粉带、粉丝和刀口，检查装盘和滑动余量。单位为厘米。"""
import unittest

import numpy as np

from kitchen import Kitchen
from noodler import _Surface
from rice_noodles import beef_chow_fun, pork_rice_noodles
from tray_mesh import RIGID


def pieces(k, name):
    return [p for p in k.parts if p.name == name]


def tone(group):
    return np.median(np.vstack([p.colors for p in group]), axis=0)


def cut(part):
    # 在桌面找长、短轴，斜着摆的肉丝也按实际刀宽量。
    angles = np.linspace(0, np.pi, 48, endpoint=False)
    spans = np.ptp(np.asarray(part.verts)[:, :2] @ [np.cos(angles), np.sin(angles)], axis=0)
    return spans.max(), spans.min()


def skin_and_volume(part):
    a, b, c = np.asarray(part.verts)[part.faces].transpose(1, 0, 2)
    normals = np.cross(b-a, c-a)
    return np.linalg.norm(normals, axis=1).sum()/2, (a*normals).sum()/6


class RiceNoodles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.beef, cls.pork = Kitchen(), Kitchen()
        beef_chow_fun(cls.beef)
        pork_rice_noodles(cls.pork)
        cls.beef.validate()
        cls.pork.validate()

    def test_each_layer_lands_on_the_plate_or_on_food_even_after_the_slide(self):
        for k in (self.beef, self.pork):
            plate, = pieces(k, "青釉 · 碟")
            xyz = np.asarray(plate.verts)
            diameter = np.ptp(xyz[:, 0])
            flat = xyz[xyz[:, 2] == 0, :2]
            # 64 边形平底取内切圆，再预留横向 1.4% 和纵向 1.05% 同时偏移的距离。
            well = np.linalg.norm(flat, axis=1).max()*np.cos(np.pi/64)
            foods = [p for p in k.parts if p.name.split("·")[0].strip() not in RIGID]
            food = np.vstack([p.verts for p in foods])
            self.assertAlmostEqual(food[:, 2].min(), 0)
            self.assertGreater(food[:, 2].max(), 3)
            self.assertGreater(np.ptp(food[:, :2], axis=0).min(), .6*diameter)
            self.assertLess(np.linalg.norm(food[:, :2], axis=1).max() + .0175*diameter, well)
            top = _Surface()
            for p in foods:
                gap = min(z-max(0, top(x, y)) for x, y, z in p.verts)
                self.assertLess(gap, .025, p.name)
                self.assertGreater(gap, -.12, p.name)
                top.add(p)

    def test_glossy_chow_fun_folds_are_wide_but_thin(self):
        bands = pieces(self.beef, "河粉")
        self.assertGreater(len(bands), 14)
        area, volume = np.array([skin_and_volume(p) for p in bands]).T
        span, _ = np.array([cut(p) for p in bands]).T
        # 对薄片，两面展开面积约为长×宽×2，厚度远小于宽度。
        self.assertGreater(np.median(area/(2*span)), 1.25)
        self.assertTrue(.10 < np.median(2*volume/area) < .27)
        self.assertGreater(np.median([np.ptp(p.verts, axis=0)[2] for p in bands]), .8)
        self.assertLess(max(p.rough for p in bands), .31)
        r, g, b = tone(bands)
        self.assertTrue(r > g + 48 and g > b + 35)

    def test_chow_fun_has_separate_short_ribbons_with_exposed_cuts(self):
        top = _Surface()
        for p in self.beef.parts:
            top.add(p)
        lengths, widths = [], []
        open_ends = 0
        for p in pieces(self.beef, "河粉"):
            # 尾端封口面扇给出截面点数，沿各截面中心量实际弧长，防止把长粉盘成小圈。
            n = len(p.verts) - p.faces[-1][0]
            rows = np.asarray(p.verts).reshape(-1, n, 3)
            centers = rows.mean(axis=1)
            lengths.append(np.linalg.norm(np.diff(centers, axis=0), axis=1).sum())
            across = np.linalg.norm(rows[:, :, None]-rows[:, None, :], axis=-1)
            widths.append(across.max(axis=(1, 2)).mean())
            for end in (rows[0], rows[-1]):
                visible = [(x, y) for x, y, z in end if top(x, y)-z < .05]
                # 朝镜头的一半至少要能辨出若干完整断头，不把只露一个角算进去。
                if end[:, 1].mean() < 0 and visible and np.linalg.norm(np.ptp(visible, axis=0)) > 1.:
                    open_ends += 1
        self.assertLess(max(lengths), 7.)
        self.assertTrue(1.48 < np.median(widths) < 2.)
        self.assertTrue(2. < np.median(np.divide(lengths, widths)) < 3.5)
        self.assertGreaterEqual(open_ends, 8)

    def test_beef_slices_have_curled_edges_and_dark_grain_among_sprouts_and_chives(self):
        slices = pieces(self.beef, "牛肉片")
        self.assertGreaterEqual(len(slices), 6)
        length, width = np.array([cut(p) for p in slices]).T
        self.assertGreater(np.median(width), 1.3)
        self.assertTrue(2.7 < np.median(length) < 5.)
        self.assertGreater(np.median([np.ptp(p.colors, axis=0)[0] for p in slices]), 42)
        self.assertLess(tone(slices)[0] + 38, tone(pieces(self.beef, "河粉"))[0])
        self.assertGreater(tone(pieces(self.beef, "豆芽"))[1], 175)
        r, g, b = tone(pieces(self.beef, "韭菜段"))
        self.assertGreater(g, max(r, b) + 32)

    def test_pale_vermicelli_is_fine_and_curved_back_on_itself(self):
        strands = pieces(self.pork, "米粉")
        self.assertGreater(len(strands), 18)
        # 对长的圆粉，4×体积/表面积约为直径。沿弯粉的长度大于俯看头尾的跨度。
        area, volume = np.array([skin_and_volume(p) for p in strands]).T
        diameter = 4*volume/area
        self.assertTrue(.12 < np.median(diameter) < .215)
        span, _ = np.array([cut(p) for p in strands]).T
        self.assertGreater(np.median(area/(np.pi*diameter*span)), 1.3)
        r, g, b = tone(strands)
        self.assertTrue(r > g > b > 122 and g > 188)

    def test_pork_is_julienned_with_carrot_cabbage_and_mushroom(self):
        pork = pieces(self.pork, "猪肉丝")
        self.assertGreaterEqual(len(pork), 10)
        length, width = np.array([cut(p) for p in pork]).T
        self.assertGreater(np.median(length/width), 3.5)
        self.assertTrue(.4 < np.median(width) < 1.)
        self.assertLess(tone(pork)[1] + 38, tone(pieces(self.pork, "米粉"))[1])
        self.assertLess(tone(pieces(self.pork, "香菇丝"))[0] + 40, tone(pork)[0])
        r, g, b = tone(pieces(self.pork, "胡萝卜丝"))
        self.assertTrue(r > 210 and r-g > 95 and g > b)
        self.assertGreater(tone(pieces(self.pork, "卷心菜"))[1], 156)


if __name__ == "__main__":
    unittest.main()
