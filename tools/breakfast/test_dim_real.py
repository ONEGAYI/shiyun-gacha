"""早茶造型回归：从实际出品量轮廓，长度单位为厘米。"""
from math import cos, pi, radians, sin
import unittest

import numpy as np

from recipes import MENU, dish


def parts(slug, name):
    cooked = dish(next(r for r in MENU if r.slug == slug))
    return [p for p in cooked.parts if p.name == name]


class DimSum(unittest.TestCase):
    def test_prawn_pockets_are_plump_and_sit_on_the_plate(self):
        prawns = parts("har_gow", "澄皮虾饺")
        self.assertEqual(len(prawns), 3)
        for p in prawns:
            x, y, z = np.asarray(p.verts).T
            # 扇褶包着鼓起的虾肉。沿盘面量各朝向的跨度，不能退回又细又长的梭形。
            widths = [np.ptp(x*cos(a) + y*sin(a)) for a in np.arange(0, pi, pi/36)]
            with self.subTest(center=(x.mean(), y.mean())):
                self.assertGreater(min(widths), .70*max(widths))
                self.assertGreater(np.ptp(z), .56*max(widths))
                self.assertAlmostEqual(min(z), 0.)

    def test_pleats_stay_over_the_belly_and_shrimp_only_blushes_through(self):
        angles = np.arange(0, 2*pi, pi/36)
        axes = np.array([np.cos(angles), np.sin(angles)])
        for p in parts("har_gow", "澄皮虾饺"):
            xyz = np.asarray(p.verts)
            # 以盘面上 3.5 mm 内的饺腹为支撑；单侧不能悬出四分之一只虾饺。
            projected = xyz[:, :2] @ axes
            foot = projected[xyz[:, 2] < .35]
            overhang = projected.max(axis=0) - foot.max(axis=0)
            with self.subTest(feature="封口", center=xyz[:, 0].mean()):
                self.assertLess(overhang.max(), .22*np.ptp(projected, axis=0).max())
            # 保留能读到的暖虾粉，但不能出现直露的鲜红色肉块。
            red, green, _ = np.asarray(p.colors).T
            with self.subTest(feature="透色", center=xyz[:, 0].mean()):
                self.assertTrue(25 < np.percentile(red-green, 99) < 75)

    def test_torn_crumb_is_not_a_ring_of_cutting_edges(self):
        half, = parts("lava_bun", "撕开半只")
        faces = np.asarray(half.faces)
        a, b, c = np.asarray(half.verts)[faces].transpose(1, 0, 2)
        normals = np.cross(b-a, c-a)
        normals /= np.linalg.norm(normals, axis=1, keepdims=True)
        # 从共边取两侧三角面。允许撕口折转、孔隙和纤维，但不能遍布锐折。
        edges = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
        order = np.lexsort(np.sort(edges).T)
        np.testing.assert_array_equal(edges[order[::2]], edges[order[1::2], ::-1])
        left, right = (order % len(faces)).reshape(-1, 2).T
        height = (a[:, 2]+b[:, 2]+c[:, 2])/3
        above_foot = (height[left] > 1) & (height[right] > 1)
        alignment = (normals[left]*normals[right]).sum(axis=1)
        self.assertLess(np.mean(alignment[above_foot] < cos(radians(50))), .08)

    def test_custard_pours_over_the_lip_and_spreads_on_landing(self):
        filling, = parts("lava_bun", "咸蛋黄流心")
        x, y, z = np.asarray(filling.verts).T
        # 同一股馅从高处流到蒸纸上，越过撕口收窄，落地才摊开。
        self.assertGreater(z.max(), 3.)
        self.assertTrue(0 <= z.min() < .08)
        puddle = z < .2
        neck = (.35 < z) & (z < .8)
        heart = z > 2.4
        self.assertGreater(np.ptp(x[puddle]), 1.25*np.ptp(x[neck]))
        self.assertGreater(np.ptp(x[heart]), 1.5*np.ptp(x[puddle]))
        self.assertLess(y[puddle].min(), y[heart].min()-.5)


if __name__ == "__main__":
    unittest.main()
