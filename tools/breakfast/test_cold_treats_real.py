"""冷饮杯的挂液、漂冰及挖球支承；直接取食器厘米坐标。"""
import unittest
from dataclasses import replace
from itertools import combinations

import numpy as np

from compact import _round_positions
from noodler import _Surface
from recipes import Recipe, dish
from test_wok_favorites_real import _pierced
from tray_mesh import from_kitchen, refine_tops


def _parts(k, name):
    return [p for p in k.parts if p.name == name]


def _radius(xyz):
    return np.linalg.norm(xyz[:, :2], axis=1)


def _wall_gap(cup, xyz, *, inside=True):
    # 盛器从外底旋到杯口再收进内底。内壁以多边形弦心距作保守估计。
    points = np.array(cup.verts)
    if inside:
        points = points[::-1]
    wall = points[:np.argmax(points[:, 2])+1]
    wall = wall[wall[:, 2] >= 0.]
    radius = np.interp(xyz[:, 2], wall[:, 2], _radius(wall))
    if inside:
        radius *= .999
    return radius - _radius(xyz)


class Cola(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = dish(Recipe("cold_treats", "cola", "可乐"))
        cls.glass, = _parts(cls.k, "可乐 · 玻璃杯")
        cls.liquid, = _parts(cls.k, "可乐 · 焦糖液")

    def test_tapered_glass_on_saucer_and_caramel_at_the_waterline(self):
        plate, = _parts(self.k, "青釉 · 碟")
        cup, liquid, china = (np.array(p.verts) for p in (self.glass, self.liquid, plate))
        foot = cup[cup[:, 2] == cup[:, 2].min()]
        self.assertAlmostEqual(foot[0, 2], china[_radius(china) <= _radius(foot).max(), 2].max())
        self.assertTrue(4.5 < np.ptp(foot[:, 0]) < .9*np.ptp(cup[:, 0]))
        line = liquid[:, 2].max()
        self.assertTrue(.3 < cup[:, 2].max()-line < 1.25)
        self.assertAlmostEqual(_radius(liquid).max(), _radius(cup[cup[:, 2] == line]).min())
        side = np.array(self.glass.colors)[(cup[:, 2] > 1.) & (cup[:, 2] < line-1.)]
        self.assertLess(np.median(side[:, 1]), 70)
        self.assertGreater(np.ptp(side[:, 1]), 100)
        red, green, blue = np.mean(self.liquid.colors, axis=0)
        self.assertGreater(red, 1.7*green)
        self.assertGreater(green, blue)
        self.assertLess(self.liquid.rough, .22)

    def test_floating_ice_has_flat_faces_and_clears_the_moving_rim(self):
        cubes = _parts(self.k, "冰方")
        self.assertTrue(3 <= len(cubes) <= 6)
        diameter = np.ptp(_parts(self.k, "青釉 · 碟")[0].verts, axis=0)[0]
        line = np.median(np.array(self.liquid.verts)[:, 2])
        for p in cubes:
            xyz = np.array(p.verts)
            low, high = xyz[:, 2].min(), xyz[:, 2].max()
            self.assertTrue(.48 < (line-low)/(high-low) < .91)
            # 两轴同时到端点时位移 0.0175 盘径；内壁按相邻顶点的弦心距算。
            space = _wall_gap(self.glass, xyz)
            self.assertGreater(space.min(), .0175*diameter)
            a, b, c = xyz[p.faces].transpose(1, 0, 2)
            n = np.cross(b-a, c-a)
            area = np.linalg.norm(n, axis=1)/2
            self.assertGreater(area[n[:, 2] > 1.8*area].sum(), 1.6)
            self.assertTrue(1.7 < np.cbrt((n*a).sum()/6) < 2.75)
            top = np.array(p.colors)[xyz[:, 2] > line]
            self.assertGreater(np.ptp(top[:, 2]), 80)
            self.assertLess(p.rough, .22)

    def test_clusters_of_fizz_sit_on_the_glass_and_the_liquid(self):
        foam = _parts(self.k, "可乐 · 液面泡")
        wall = _parts(self.k, "可乐 · 壁泡")
        self.assertGreaterEqual(len(foam), 18)
        self.assertGreaterEqual(len(wall), 35)
        line = np.median(np.array(self.liquid.verts)[:, 2])
        for p in foam:
            z = np.array(p.verts)[:, 2]
            self.assertTrue(z.min() <= line < z.max())
        sizes = [np.ptp(p.verts, axis=0).max() for p in wall]
        self.assertTrue(.04 < min(sizes) < max(sizes)*.5 < .16)
        for p in wall:
            xyz = np.array(p.verts)
            gap = -_wall_gap(self.glass, xyz, inside=False)
            self.assertTrue(-.035 < gap.min() < 0. < gap.max() < .055)

    def test_separate_cubes_leave_cola_visible_between_them(self):
        angles = np.deg2rad(np.arange(0, 360, 3))
        axes = np.array([np.cos(angles), np.sin(angles)])
        spans = [np.array(p.verts)[:, :2] @ axes for p in _parts(self.k, "冰方")]
        for a, b in combinations(spans, 2):
            self.assertGreater((a.min(0)-b.max(0)).max(), .035)

    def test_open_red_straw_clears_glass_and_extends_above_ice(self):
        straw, = _parts(self.k, "纸吸管")
        xyz = np.array(straw.verts)
        lip = max(z for x, y, z in self.glass.verts)
        self.assertLess(xyz[:, 2].min(), np.median(np.array(self.liquid.verts)[:, 2]))
        self.assertTrue(1.8 < xyz[:, 2].max()-lip < 3.7)
        margin = .0175*np.ptp(_parts(self.k, "青釉 · 碟")[0].verts, axis=0)[0]
        self.assertGreater(_wall_gap(self.glass, xyz[xyz[:, 2] <= lip+.13]).min(), margin)
        red, green, blue = np.array(straw.colors).T
        self.assertGreater(np.mean((red > 180) & (green < 90)), .2)
        self.assertGreater(np.mean((green > 200) & (blue > 185)), .14)
        self.assertGreater(np.mean(red < 90), .08)


class IceCream(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = dish(Recipe("cold_treats", "ice_cream", "冰淇淋"))
        cls.cup, = _parts(cls.k, "青釉 · 甜品杯")
        cls.scoops = [p for p in cls.k.parts if p.name.startswith("冰淇淋 · ")]

    def test_pair_on_flat_base_supports_the_back_scoop_without_hitting_the_rim(self):
        self.assertEqual(len(self.scoops), 3)
        cup = np.array(self.cup.verts)
        rim = cup[:, 2].max()
        self.assertTrue(1.5 < rim < 3.5)
        low1, low2, upper = sorted(self.scoops, key=lambda p: min(z for x, y, z in p.verts))
        for p in self.scoops:
            xyz = np.array(p.verts)
            inside = xyz[xyz[:, 2] <= rim]
            self.assertGreater(xyz[:, 2].max(), rim+2.)
            if len(inside):
                gap = _wall_gap(self.cup, inside)
                self.assertGreater(gap.min(), .0175*np.ptp(cup[:, 0]))
        for p in (low1, low2):
            xyz = np.array(p.verts)
            self.assertAlmostEqual(xyz[:, 2].min(), 0.)
            self.assertGreater(np.ptp(xyz[xyz[:, 2] == 0., 0]), 1.)
            support = _Surface()
            support.add(p)
            gap = min(z-support(x, y) for x, y, z in upper.verts)
            self.assertTrue(-.55 < gap < .015, gap)

    def test_three_flavors_have_raked_tops_and_ragged_edges(self):
        berry, cream, cocoa = (np.median(_parts(self.k, "冰淇淋 · "+name)[0].colors, axis=0)
                              for name in ("草莓", "香草", "巧克力"))
        self.assertTrue(berry[0]-berry[1] > 65 and berry[2] > 105)
        self.assertTrue(cream[1] > 199 and cream[2] < cream[1]-20)
        self.assertTrue(cocoa[1] < 98 and cocoa[0] > cocoa[1]+42)
        for p in self.scoops:
            xyz = np.array(p.verts)
            z = (xyz[:, 2]-xyz[:, 2].min())/np.ptp(xyz[:, 2])
            top = np.array(p.colors)[z > .55]
            self.assertGreater(np.ptp(np.percentile(top[:, 2], [5, 95])), 32.)
            # 下半部有挖勺推出的碎边，而不是光滑球面。
            center = (xyz.min(0)+xyz.max(0))*.5
            skirt = _radius(xyz[(z > .26) & (z < .40)]-center)
            self.assertGreater(np.ptp(skirt), .45)
            self.assertGreater(p.rough, .44)

    def test_scoops_cover_the_center_of_the_cup_in_both_phone_views(self):
        # 从成品正中竖切，两机位都不能在后球下方看见杯底。
        vertices, _ = from_kitchen(self.k)
        offset = 0
        sections = []
        for p in self.k.parts:
            points = vertices[offset:offset+len(p.verts), :3]
            offset += len(p.verts)
            if p not in self.scoops:
                continue
            triangles = points[p.faces]
            a, b = triangles.reshape(-1, 3), np.roll(triangles, -1, axis=1).reshape(-1, 3)
            cross = (a[:, 0] <= 0) & (b[:, 0] > 0)
            a, b = a[cross], b[cross]
            sections.append(a + (b-a)*(a[:, :1]/(a-b)[:, :1]))
        for tilt in np.deg2rad([39, 26]):
            direction = [0, np.cos(tilt), -np.sin(tilt)]
            front = np.vstack(sections[:-1]) @ direction
            rear = sections[-1] @ direction
            self.assertGreater(front.max(), rear.min())

    def test_toasted_wafer_is_thin_and_tucked_into_the_scoops(self):
        wafer, = _parts(self.k, "格纹薄脆")
        xyz = np.array(wafer.verts)
        axis = np.linalg.svd(xyz-xyz.mean(0), full_matrices=False)[2]
        height, width, thickness = np.ptp(xyz @ axis.T, axis=0)
        self.assertTrue(.1 < thickness < .5 and 1.8 < width < height < 5.5)
        support = _Surface()
        for p in self.scoops:
            support.add(p)
        gaps = [z-support(x, y) for x, y, z in wafer.verts]
        self.assertLess(min(gaps), -.3)
        self.assertGreater(np.mean(np.array(gaps) > .03), .46)
        red, green, blue = np.median(wafer.colors, axis=0)
        self.assertTrue(red > green+40 and green > blue+40)
        self.assertGreater(np.ptp(wafer.colors, axis=0)[1], 72)

    def test_pressed_cocoa_base_does_not_pierce_itself_before_or_after_l3_rounding(self):
        cocoa, = _parts(self.k, "冰淇淋 · 巧克力")
        self.assertFalse(_pierced(cocoa))
        v, f = refine_tops(*from_kitchen(self.k))
        xyz = v[:, :3].astype("<f4").astype(float)
        _round_positions(xyz, f, 8192)
        start = sum(len(p.verts) for p in self.k.parts[:self.k.parts.index(cocoa)])
        points = xyz[start:start+len(cocoa.verts)] * np.ptp(self.cup.verts, axis=0)[0]
        self.assertFalse(_pierced(replace(cocoa, verts=points)))
