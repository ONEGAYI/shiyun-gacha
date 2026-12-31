"""虾肠实模：量浅碟中的豉油、湿米皮与朝镜头的卷口，单位为厘米。"""
from collections import Counter
import unittest

import numpy as np

from cheung_fun import cheung_fun
from kitchen import Kitchen


def outline(xy):
    angles = np.linspace(0, 2*np.pi, 64, endpoint=False)
    return (xy @ np.array([np.cos(angles), np.sin(angles)])).max(axis=0)


class CheungFun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Kitchen()
        cheung_fun(cls.k)
        cls.k.validate()
        cls.rolls = [p for p in cls.k.parts if p.name == "鲜虾肠粉"]

    def test_shallow_soy_pool_stays_inside_the_flat_well(self):
        plate, = (p for p in self.k.parts if p.name.startswith("青釉"))
        soy, = (p for p in self.k.parts if p.name.startswith("豉油 · "))
        china = np.asarray(plate.verts)
        flat = china[china[:, 2] == 0, :2]
        pool = np.asarray(soy.verts)
        self.assertLess(china[:, 2].min(), 0)
        self.assertAlmostEqual(pool[:, 2].min(), 0)
        self.assertTrue(.04 < pool[:, 2].max() < .14)
        self.assertGreater(min(outline(flat) - outline(pool[:, :2])), .08)
        self.assertGreater(min(outline(pool[:, :2])), 5.)
        self.assertLess(soy.rough, .26)

    def test_dark_pool_leaves_only_local_amber_streaks_on_white_skin(self):
        soy = next(p for p in self.k.parts if p.name.startswith("豉油 · "))
        self.assertLess(np.median(np.asarray(soy.colors)[:, 0]), 130)
        for roll in self.rolls:
            # 池底色深，粉皮上的少量薄汁透黄。露出的粉虾不算酱色。
            top = np.asarray(roll.verts)[:, 2] > .85
            red, green, blue = np.asarray(roll.colors)[top].T
            stain = (red < 228) & (red-green > 30) & (green-blue > 30)
            self.assertTrue(.005 < np.mean(stain) < .15)

    def test_three_long_soft_rolls_rest_in_the_pool(self):
        self.assertEqual(len(self.rolls), 3)
        plate = next(p for p in self.k.parts if p.name.startswith("青釉"))
        china = np.asarray(plate.verts)
        well = outline(china[china[:, 2] == 0, :2])
        for roll in self.rolls:
            xyz = np.asarray(roll.verts)
            z = xyz[:, 2]
            span = outline(xyz[:, :2])
            widths = sum(np.split(span, 2))
            # 蒸软的粉皮贴住碟心，不是等长等宽的团子，也不是圆筒。
            self.assertGreater(max(widths), 2.8*min(widths))
            self.assertTrue(1.4 < z.max() < .7*min(widths))
            self.assertAlmostEqual(z.min(), 0)
            foot = outline(xyz[z < .01, :2])
            self.assertGreater(min(sum(np.split(foot, 2))), 1.5)
            self.assertGreater(min(well - span), .1)

    def test_translucent_body_and_exposed_prawn_in_a_closed_lip(self):
        for roll in self.rolls:
            x, y, z = np.asarray(roll.verts).T
            red, green, _ = np.asarray(roll.colors).T
            # 朝镜头的端头露出虾仁，背上只能透出浅浅的虾粉。
            _, axes = np.linalg.eigh(np.cov([x, y]))
            axis = axes[:, -1]
            along = (x*axis[0] + y*axis[1])*np.sign(axis @ [.11, -1])
            back = (z > .85) & (along < along.max()-1.) & (along > along.min()+1.)
            tint = red[back] - green[back]
            self.assertGreater(np.mean(tint < 20), .35)
            self.assertTrue(38 < np.percentile(tint, 95) < 80)
            lip = along > along.max()-1.
            prawn = lip & (red > 210) & (red-green > 85)
            self.assertGreater(np.ptp((x+.11*y)[prawn]), .65)
            self.assertGreater(np.ptp(z[lip & (green > 210)]), .65)
            # 断口要连着折回的内壁，不能依赖渲染时的双面着色掩盖空洞。
            edges = Counter((a, b) for tri in roll.faces
                            for a, b in zip(tri, tri[1:]+tri[:1]))
            self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()))

    def test_scallion_rings_rest_on_the_rice_skin(self):
        rings = [p for p in self.k.parts if p.name == "葱花"]
        self.assertTrue(5 <= len(rings) <= 16)
        surface = np.vstack([np.asarray(p.verts) for p in self.rolls])
        for ring in rings:
            xyz = np.asarray(ring.verts)
            self.assertGreater(xyz[:, 2].min(), .65)
            self.assertLess(np.ptp(xyz, axis=0).max(), .86)
            self.assertLess(np.ptp(xyz[:, 2]), .38)  # 薄切葱圈，不用直立的长葱段。
            nearby = np.abs(surface[:, :2] - xyz[:, :2].mean(axis=0)).max(axis=1) < 1.
            delta = surface[nearby, None] - xyz[None, :]
            self.assertLess(np.linalg.norm(delta, axis=2).min(), .22)


if __name__ == "__main__":
    unittest.main()
