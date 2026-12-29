"""独饮与早点套餐：同一只杯里是同一份豆浆，透视和承托可以不同。"""
import unittest

import numpy as np

from recipes import MENU, dish
from tray_mesh import from_kitchen


class SharedSoy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from soyware import soy_milk
        cls.single = soy_milk()
        cls.combo = dish(next(r for r in MENU if r.slug == "soy_cruller"))

    def test_one_cup_in_both_servings(self):
        def cup(k):
            start = next(i for i, p in enumerate(k.parts) if p.name == "青釉 · 豆浆杯")
            return k.parts[start:next((i for i,p in enumerate(k.parts) if p.name == "长碟"), len(k.parts))]
        single, combo = cup(self.single), cup(self.combo)
        self.assertEqual([p.name for p in single], [p.name for p in combo])
        self.assertIn("豆浆", [p.name for p in combo])
        self.assertIn("青釉 · 把手", [p.name for p in combo])
        offset = np.subtract(combo[0].verts[0], single[0].verts[0])
        for one, two in zip(single, combo):
            self.assertEqual(one.faces, two.faces)
            self.assertEqual(one.colors, two.colors)
            self.assertEqual(one.rough, two.rough)
            np.testing.assert_allclose(one.verts, two.verts-offset, atol=1e-7)
        solo, _ = from_kitchen(self.single)
        self.assertFalse(solo[:, 11].any())

    def test_drink_is_inside_the_lip_with_room_for_foam(self):
        body = next(p for p in self.single.parts if p.name == "青釉 · 豆浆杯")
        cup = np.asarray(body.verts)
        milk = np.asarray(next(p for p in self.single.parts if p.name == "豆浆").verts)
        self.assertAlmostEqual(0., cup[:, 2].min())
        self.assertTrue(.25 < cup[:, 2].max() - milk[:, 2].max() < .9)
        foam = [np.array(p.verts) for p in self.single.parts if p.name == "豆香泡沫"]
        radii = [np.ptp(spot[:, 0]) / 2 for spot in foam]
        self.assertGreater(len(foam), 30)
        self.assertGreater(max(radii), 3*min(radii))
        self.assertTrue(all(np.linalg.norm(p[:, :2], axis=1).max() < np.ptp(milk[:, 0])/2
                            for p in foam))
        self.assertTrue(all(p[:, 2].min() <= milk[:, 2].max() < cup[:, 2].max() and
                            p[:, 2].max() < cup[:, 2].max() for p in foam))

    def test_brush_paint_hugs_the_porcelain_without_casting_a_second_shadow(self):
        # 釉下彩位于瓷胎外，但要比近场采样的起点更贴杯面，不该另投一条黑影。
        body = np.array(next(p.verts for p in self.single.parts if p.name == "青釉 · 豆浆杯"))
        h = np.unique(body[:, 2])
        # 只在外侧母线拟合，不能拿同高度的内壁当基准。
        radius = np.hypot(body[:, 0], body[:, 1])
        side = np.array([radius[body[:, 2] == level].max() for level in h])
        mid = (h >= 1.82) & (h <= 6.90)
        z0, z1 = h[mid][[0, -1]]
        r0, r1 = side[mid][[0, -1]]
        strokes = np.concatenate([p.verts for p in self.single.parts if p.name.startswith("青弦纹 · ")])
        skin = r0+(strokes[:, 2]-z0)*(r1-r0)/(z1-z0)
        gap = np.linalg.norm(strokes[:, :2], axis=1) - skin
        self.assertGreater(gap.min(), 0.)
        self.assertLess(gap.max(), .009)

    def test_both_vessels_rest_on_table_without_overlap(self):
        plate = np.array(next(p for p in self.combo.parts if p.name == '长碟').verts)
        cup = np.concatenate([p.verts for p in self.combo.parts[:next(
            i for i, p in enumerate(self.combo.parts) if p.name == "长碟")]])
        normal = np.linalg.eigh(np.cov(plate[:, :2].T))[1][:, 0]
        normal *= np.sign((plate[:, :2].mean(0) - cup[:, :2].mean(0)) @ normal)
        self.assertLess((cup[:, :2] @ normal).max(), (plate[:, :2] @ normal).min())
        self.assertAlmostEqual(cup[:, 2].min(), plate[:, 2].min())
