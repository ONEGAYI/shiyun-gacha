"""从摆盘后的厘米制网格取截面，不依赖造型器的环数、顶点顺序或随机种子。"""
import unittest

import numpy as np

from recipes import MENU, dish
from tray_mesh import RIGID


def _sections(triangles, y):
    # 截平面切过三角形的两条边，得到 XZ 平面上的线段。
    a = triangles
    b = np.roll(a, 1, axis=1)
    cut = (a[:, :, 1] > y) != (b[:, :, 1] > y)
    a, b = a[cut], b[cut]
    t = (y-a[:, 1]) / (b[:, 1]-a[:, 1])
    return (a[:, ::2] + t[:, None]*(b[:, ::2]-a[:, ::2])).reshape(-1, 2, 2)


def _hits(segments, x):
    """竖直射线穿过各段的高度；交换坐标即可水平取样。"""
    a, b = segments.transpose(1, 0, 2)
    keep = (a[:, 0] > x) != (b[:, 0] > x)
    a, b = a[keep], b[keep]
    return a[:, 1] + (x-a[:, 0])*(b[:, 1]-a[:, 1])/(b[:, 0]-a[:, 0])


class Cruller(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kitchen = dish(next(r for r in MENU if r.slug == "soy_cruller"))
        # 用瓷碟的长轴定前后，整盘旋转不改变取样。
        tray = np.array(next(p.verts for p in kitchen.parts if p.name == "长碟"))
        center = tray[:, :2].mean(axis=0)
        _, axes = np.linalg.eigh(np.cov(tray[:, :2].T))
        x, y = axes[:, 1]
        frame = np.array([[y, x], [-x, y]]) * np.sign(y)
        food = {-1: [], 1: []}
        for p in kitchen.parts:
            if p.name.split("·")[0].strip() not in RIGID:
                xyz = np.array(p.verts)
                xyz[:, :2] = (xyz[:, :2]-center) @ frame
                side = -1 if xyz[:, 0].mean() < 0 else 1
                food[side].append(xyz[p.faces])
        cls.sticks = {side: np.concatenate(faces) for side, faces in food.items()}

    def test_crust_and_blisters_share_one_closed_shell_resting_on_the_plate(self):
        for side, stick in self.sticks.items():
            with self.subTest(side=side):
                points, ids = np.unique(stick.reshape(-1, 3), axis=0, return_inverse=True)
                # 同一条边正反各用一次；一根油条连同撕口、鼓泡只围出一个实体。
                ids = ids.reshape(-1, 3)
                end = np.roll(ids, 1, axis=1)
                edges = ids*len(points)+end
                self.assertEqual(len(np.unique(edges)), edges.size)
                np.testing.assert_array_equal(np.sort(edges.ravel()),
                                              np.sort((end*len(points)+ids).ravel()))
                self.assertEqual(len(points)-len(ids)//2, 2)
                self.assertGreaterEqual(points[:, 2].min(), -1e-6)
                contact = points[points[:, 2] < .01, 1]
                self.assertTrue(contact.size)
                self.assertGreater(np.ptp(contact), 6.)

    def test_two_lobes_are_joined_through_the_waist_and_twist_together(self):
        for side, stick in self.sticks.items():
            connected, dips, roll = 0, [], []
            for y in np.linspace(-5.8, 5.8, 13):
                arc = _sections(stick, y)
                # 双股压合后，中腰处应只穿过两道外壁，而非四道管壁。
                middle = (arc[:, :, 1].max()+arc[:, :, 1].min())/2
                connected += len(_hits(arc[:, :, ::-1], middle)) == 2
                left, right = arc[:, :, 0].min(), arc[:, :, 0].max()
                top = [max(_hits(arc, x)) for x in np.linspace(left, right, 31)[1:-1]]
                a, b = max(top[:14]), max(top[15:])
                dips.append(min(a, b)-min(top[9:20]))
                roll.append(a-b)
            with self.subTest(side=side):
                self.assertGreaterEqual(connected, 10)
                self.assertGreater(np.median(dips), .3)   # 中缝比低的一股还低 3 mm
                self.assertGreater(np.ptp(roll), .6)      # 沿长轴有可见的翻转

    def test_torn_end_has_air_pockets_separated_by_crumb(self):
        # 顺着斜撕口向内切片。穿过两层气室和其间的面筋，至少会经过六层边界。
        right = self.sticks[1].copy()
        right[:, :, 1] -= .5*right[:, :, 2]
        front = right[:, :, 1].min()
        spans = []
        for depth in np.linspace(.25, 1.1, 12):
            arc = _sections(right, front+depth)
            xs = np.linspace(arc[:, :, 0].min(), arc[:, :, 0].max(), 33)
            pockets = [len(_hits(arc, x)) >= 6 for x in xs[1:-1]]
            spans.append(min(sum(pockets[:15]), sum(pockets[-15:])))
        self.assertGreaterEqual(max(spans), 3)  # 两股都能看到多孔，排除零星小凸点


class ScallionPie(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        k = dish(next(r for r in MENU if r.slug == "scallion_pie"))
        cls.food = []
        for p in k.parts:
            if p.name.split("·")[0].strip() in RIGID:
                continue
            xyz = np.array(p.verts)
            a, b, c = xyz[p.faces].transpose(1, 0, 2)
            normal = .5*np.cross(b-a, c-a)
            z = (a[:, 2]+b[:, 2]+c[:, 2])/3
            rgb = np.array(p.colors)[p.faces].mean(axis=1).T
            cls.food.append((p.name, xyz[:, 2].min(), normal, z, rgb))

    def test_rolled_sheet_keeps_a_broad_unbroken_center_and_a_smaller_torn_piece(self):
        # 俯视投影面积按上表面计算；烙花、葱粒不计作一块饼。
        areas = []
        for _, bottom, normal, _, _ in self.food:
            area = np.maximum(0., normal[:, 2]).sum()
            if area > 10.:
                areas.append(area)
                self.assertAlmostEqual(bottom, 0., places=5)
        # 原饼直径约 15 cm。保住半张以上的卷心，不再等角分切。
        self.assertEqual(len(areas), 2)
        self.assertGreater(max(areas), 100.)
        self.assertGreater(min(areas), 20.)

    def test_skillet_browning_leaves_pale_dough_and_green_scallions_visible(self):
        wheat = toast = green = 0.
        for _, _, normal, z, (r, g, blue) in self.food:
            area = normal[:, 2]
            top = (z > .68) & (area > .65*np.linalg.norm(normal, axis=1))
            wheat += area[top & (g > 185) & (blue > 125)].sum()
            toast += area[top & (r > g+48) & (g < 125)].sum()
            green += area[top & (g > r) & (g > blue+25)].sum()
        self.assertGreater(wheat, 25.)
        self.assertGreater(toast, 5.)
        self.assertGreater(green, 2.)

    def test_scallions_show_between_the_flaky_layers_not_only_on_top(self):
        for name, _, normal, z, (r, g, blue) in self.food:
            if np.maximum(0., normal[:, 2]).sum() <= 10.:
                continue
            area = np.linalg.norm(normal, axis=1)
            # 取接近竖直、低于上皮的断面；用面积排除几个偶然变色的尖点。
            edge = (abs(normal[:, 2]) < .75*area) & (z > .15) & (z < .85)
            with self.subTest(piece=name):
                self.assertGreater(area[edge & (g > r) & (g > blue+25)].sum(), .15)
                self.assertGreater(area[edge & (g > 180) & (blue > 110)].sum(), 2.)


if __name__ == "__main__":
    unittest.main()
