"""在成盘网格上区分手撕叶、整株长叶和斜切白帮。单位：厘米。"""
from collections import Counter
from math import hypot
from types import SimpleNamespace
import unittest

import numpy as np

from kitchen import Kitchen
from leafy_sides import garlic_lettuce, torn_cabbage, vinegar_cabbage
from noodler import _Surface
from tray_mesh import RIGID


def _dimensions(p):
    # 用俯视面积反推平均厚度，不把卷起的叶尖当成叶肉。
    pts = np.asarray(p.verts)
    a, b, c = pts[p.faces].transpose(1, 0, 2)
    n = np.cross(b-a, c-a)
    volume = np.sum(a*n)/6
    area = np.maximum(0., n[:, 2]).sum()/2
    angles = np.arange(60)*np.pi/60
    spans = np.ptp(pts[:, :2] @ [np.cos(angles), np.sin(angles)], axis=0)
    return spans.max(), spans.min(), volume/area


def _notches(p):
    # 取叶面外轮廓，数明显朝内凹的转角。只掀高四角的矩形没有撕口。
    xy = np.asarray(p.verts)[:, :2]
    edges = set()
    for face in p.faces:
        a, b, c = xy[list(face)]
        u, v = b-a, c-a
        if u[0]*v[1]-u[1]*v[0] > 1e-7:
            edges.update(zip(face, face[1:]+face[:1]))
    rim = {i: j for i, j in edges if (j, i) not in edges}
    count = 0
    for i, j in rim.items():
        u, v = xy[j]-xy[i], xy[rim[j]]-xy[j]
        if u[0]*v[1]-u[1]*v[0] < -.2*np.linalg.norm(u)*np.linalg.norm(v):
            count += 1
    return count


def _gap(p, top, bed):
    # 不只量四角：再量叶背三角面内部及边上的四分点。
    a, b, c = np.asarray(p.verts)[p.faces].transpose(1, 0, 2)
    down = np.cross(b-a, c-a)[:, 2] < -1e-8
    samples = np.vstack([p.verts, ((a+b+c)/3)[down]] +
                        [((t*a+u*b+(4-t-u)*c)/4)[down]
                         for t in range(4) for u in range(5-t) if max(t, u, 4-t-u) < 4])
    gap = min(z-max(0., top(x, y)) for x, y, z in samples.tolist())
    if gap > .02:
        # 尖褶有时只托住三角面内部一点。翻面反查下面食材的顶点，再细查交叉的边。
        back = _Surface()
        back.add(SimpleNamespace(verts=[(x, y, 10-z) for x, y, z in p.verts],
                                 faces=[(i, n, j) for i, j, n in p.faces]))
        gap = min(gap, min(10-z-back(x, y) for x, y, z in bed))
        if gap > .02:
            start = np.vstack((a[down], b[down], c[down]))
            end = np.vstack((b[down], c[down], a[down]))
            for t in np.arange(1, 128)/128:
                points = (start+t*(end-start)).tolist()
                gap = min(gap, min(z-max(0., top(x, y)) for x, y, z in points))
                if gap <= .02:
                    break
    return gap


class LeafySides(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plates = {}
        for recipe in (torn_cabbage, garlic_lettuce, vinegar_cabbage):
            k = Kitchen()
            recipe(k)
            k.validate()
            cls.plates[recipe] = k.parts

    def test_torn_leaves_curl_at_jagged_edges_and_show_green_and_yellow(self):
        leaves = [p for p in self.plates[torn_cabbage] if p.name == "手撕包菜叶"]
        self.assertGreaterEqual(len(leaves), 24)
        length, width, thick = np.median([_dimensions(p) for p in leaves], axis=0)
        self.assertTrue(3.2 < length < 5.8 and width > 2.)
        self.assertTrue(.07 < thick < .22)
        self.assertGreaterEqual(np.median([_notches(p) for p in leaves]), 4)
        self.assertGreater(np.median([np.ptp(np.asarray(p.verts)[:, 2]) for p in leaves]), .72)
        r, g, b = np.vstack([p.colors for p in leaves]).T
        self.assertGreater(np.mean(g > r+23), .16)
        self.assertGreater(np.mean((r > 210) & (g > 170) & (b < 170)), .18)

    def test_blanching_preserves_long_wavy_blades_and_pale_ribs(self):
        leaves = [p for p in self.plates[garlic_lettuce] if p.name == "生菜长叶"]
        self.assertGreaterEqual(len(leaves), 6)
        for p in leaves:
            length, width, thick = _dimensions(p)
            self.assertTrue(length > 8.5 and length > 2.2*width and width > 2.5)
            self.assertTrue(.065 < thick < .25)
            x, y, z = np.asarray(p.verts).T
            self.assertGreater(np.ptp(z), .82)
            r, g, b = np.asarray(p.colors).T
            base, blade = x < x.min()+.22*np.ptp(x), x > x.max()-.36*np.ptp(x)
            self.assertGreater(np.mean((b[base] > 115) & (g[base] > 181)), .15)
            self.assertGreater(np.median(g[blade]-r[blade]), 44)
            self.assertLess(p.rough, .31)
        garlic = [p for p in self.plates[garlic_lettuce] if p.name == "蒜蓉"]
        self.assertGreaterEqual(len(garlic), 40)
        self.assertTrue(.22 < np.median([_dimensions(p)[0] for p in garlic]) < .58)
        r, g, b = np.median(np.vstack([p.colors for p in garlic]), axis=0)
        self.assertTrue(r > g+25 and g > b+50)

    def test_garlic_sauce_stains_the_blades_near_the_mince(self):
        parts = self.plates[garlic_lettuce]
        centers = np.stack([np.mean(p.verts, axis=0) for p in parts if p.name == "蒜蓉"])
        leaves = [p for p in parts if p.name == "生菜长叶"]
        color = np.vstack([p.colors for p in leaves])
        points = np.vstack([p.verts for p in leaves])
        coated = points[color[:, 0] > color[:, 1]+19]
        self.assertGreater(len(coated), 45)
        self.assertLess(len(coated), len(points)*.18)
        nearest = np.linalg.norm(coated[:, None, :2]-centers[None, :, :2], axis=2).min(axis=1)
        self.assertLess(np.percentile(nearest, 90), 1.)

    def test_vinegar_glazes_thick_stems_and_thinner_yellow_hearts(self):
        parts = self.plates[vinegar_cabbage]
        stalks = [p for p in parts if p.name == "斜刀白菜帮"]
        leaves = [p for p in parts if p.name == "黄心白菜叶"]
        self.assertGreater(min(len(stalks), len(leaves)), 15)
        length, width, thick = np.median([_dimensions(p) for p in stalks], axis=0)
        self.assertTrue(2.5 < length < 4.5 and 1.3 < width < 2.9)
        self.assertGreater(thick, .28)
        self.assertGreater(thick, 2*np.median([_dimensions(p)[2] for p in leaves]))
        r, g, b = np.vstack([p.colors for p in stalks]).T
        self.assertGreater(np.mean((r > 230) & (g > 196) & (b > 151)), .3)
        r, g, b = np.median(np.vstack([p.colors for p in leaves]), axis=0)
        self.assertTrue(r > 198 and g > 153 and b < g-72)
        pool, = [p for p in parts if p.name.startswith("酱汁底")]
        r, g, b = np.median(pool.colors, axis=0)
        self.assertTrue(r > 1.6*g and g > b+36)
        self.assertGreater(max(x for x, y, z in pool.verts), 6.8)

    def test_dried_chilli_segments_have_open_ends(self):
        for recipe in (torn_cabbage, vinegar_cabbage):
            chillies = [p for p in self.plates[recipe] if p.name == "干辣椒"]
            self.assertTrue(4 <= len(chillies) <= 12)
            for p in chillies:
                self.assertEqual(2*len(p.verts)-len(p.faces), 0)
                r, g, b = np.median(p.colors, axis=0)
                self.assertGreater(r, g+85)

    def test_blade_edges_do_not_double_back_through_the_leaf(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                for p in parts:
                    if not p.name.endswith(("叶", "帮")):
                        continue
                    # 同一叶片在每个平面位置只有叶面和叶背。叶缘可以皱、不能交叉翻面。
                    highest = {}
                    for x, y, z in p.verts:
                        highest[x, y] = max(z, highest.get((x, y), z))
                    face_up = np.array([z == highest[x, y] for x, y, z in p.verts])[p.faces].all(axis=1)
                    a, b, c = np.asarray(p.verts)[p.faces][face_up].transpose(1, 0, 2)
                    self.assertGreater(np.cross(b-a, c-a)[:, 2].min(), 1e-7, p.name)

    def test_closed_food_is_supported_and_stays_on_the_flat_after_sliding(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                plate, = [p for p in parts if p.name == "青釉 · 碟"]
                radii = np.max(np.asarray(plate.verts)[:, :2], axis=0)
                shift = 2*radii.max()*hypot(.014, .0105)
                top, bed = _Surface(), []
                for p in parts:
                    x, y, z = np.asarray(p.verts).T
                    reach = np.hypot(x/radii[0], y/radii[1]).max()
                    if p.name.startswith("酱汁底"):
                        self.assertLess(reach, .78*np.cos(np.pi/64))
                        self.assertEqual(z.min(), 0.)
                        self.assertTrue(.02 < z.max() < .09)
                        self.assertLess(p.rough, .2)
                    if p.name.split("·")[0].strip() in RIGID:
                        continue
                    self.assertLess(reach+shift/radii.min(), .78*np.cos(np.pi/64))
                    self.assertGreaterEqual(z.min(), -1e-7)
                    edges = Counter((i, j) for f in p.faces for i, j in zip(f, f[1:]+f[:1]))
                    self.assertTrue(all(n == edges[j, i] == 1 for (i, j), n in edges.items()), p.name)
                    gap = _gap(p, top, bed)
                    self.assertTrue(-.02 <= gap <= .02, (p.name, gap))
                    top.add(p)
                    bed.extend(p.verts)


if __name__ == "__main__":
    unittest.main()
