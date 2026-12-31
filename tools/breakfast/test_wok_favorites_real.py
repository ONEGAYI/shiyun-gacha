"""三盘家常菜的实模：刀口、配色、装盘和滑动范围，长度为厘米。"""
from collections import Counter
from dataclasses import replace
from math import hypot
import unittest

import numpy as np

from compact import _round_positions
from kitchen import Kitchen
from noodler import _Surface
from tray_mesh import from_kitchen, refine_tops
from wok_favorites import braised_prawns, kung_pao_chicken, tomato_eggs


def _parts(k, name):
    return [p for p in k.parts if p.name == name]


def _span(p):
    return np.ptp(p.verts, axis=0)


def _has_fold(p):
    # 以向上三角面的重心为探针，若竖线上还有另一张向上表皮，就有折回的上层。
    a, b, c = np.array(p.verts)[p.faces].transpose(1, 0, 2)
    upper = np.cross(b-a, c-a)[:, 2] > 1e-8
    a, b, c = (t[upper, :2] for t in (a, b, c))
    x, y = ((a+b+c)/3).T
    inside = np.ones((len(a), len(a)), bool)
    for start, end in ((a, b), (b, c), (c, a)):
        dx, dy = (end-start).T
        inside &= (y[:, None]-start[:, 1])*dx - (x[:, None]-start[:, 0])*dy > 1e-8
    return np.any(inside.sum(axis=1) >= 2)


def _pierced(p):
    # 先用包围盒筛选一轮，再测蛋片的每条边是否从另一层三角面内部穿过。
    f = np.asarray(p.faces)
    i, j = f.ravel(), np.roll(f, -1, axis=1).ravel()
    verts = np.asarray(p.verts)
    start, end = verts[i[i < j]], verts[j[i < j]]
    tris = verts[f]
    low, high = tris.min(1), tris.max(1)
    a, b = np.minimum(start, end), np.maximum(start, end)
    overlap = np.ones((len(a), len(f)), bool)
    for axis in range(3):
        overlap &= (a[:, axis, None] <= high[:, axis]) & (b[:, axis, None] >= low[:, axis])
    edge, face = np.nonzero(overlap)
    u, v, w = tris[face].transpose(1, 0, 2)
    n = np.cross(v-u, w-u)
    s, e = start[edge], end[edge]
    ds, de = ((n*(x-u)).sum(1) for x in (s, e))
    through = (ds * de < -1e-14)
    for x, y in ((u, v), (v, w), (w, u)):
        side = (np.cross(x-s, y-s)*(e-s)).sum(1)
        through &= side*(de-ds) > 1e-14
    return np.any(through)


class WokFavorites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chicken, cls.prawns, cls.eggs = Kitchen(), Kitchen(), Kitchen()
        for recipe, dish in ((kung_pao_chicken, cls.chicken),
                             (braised_prawns, cls.prawns), (tomato_eggs, cls.eggs)):
            recipe(dish)
            dish.validate()

    def test_solid_food_stays_inside_well_when_served(self):
        for k in (self.chicken, self.prawns, self.eggs):
            china, = _parts(k, "青釉 · 碟")
            xyz = np.array(china.verts)
            flat = np.linalg.norm(xyz[xyz[:, 2] == 0, :2], axis=1).max()
            diameter = _span(china)[0]
            # 偏移取两个轴同时到极值，盘沿按内接多边形的边心距算。
            margin = diameter * hypot(.014, .0105)
            mobile = [p for p in k.parts[4:] if not p.name.startswith("酱汁底")]
            self.assertTrue(mobile)
            food = np.vstack([p.verts for p in mobile])
            self.assertAlmostEqual(food[:, 2].min(), 0., places=5)
            radius = np.linalg.norm(food[:, :2], axis=1)
            self.assertGreater(radius.max(), flat*.78)
            lip = np.interp(food[:, 2], [0., .144, .475, .93, 1.24],
                            [flat, diameter*.412, diameter*.44, diameter*.465, diameter*.4825])
            self.assertGreater(np.min(lip*.998 - radius - margin), 0.)

    def test_main_pieces_touch_plate_or_lower_food(self):
        for k in (self.chicken, self.prawns, self.eggs):
            surface = _Surface()
            for p in k.parts[4:]:
                if p.name.startswith("酱汁底"):
                    continue
                if p.name in ("鸡丁", "花生仁", "干辣椒段", "葱段", "带头对虾", "番茄瓣", "嫩蛋", "葱花"):
                    gaps = [z - max(0., surface(x, y)) for x, y, z in p.verts]
                    self.assertLess(min(gaps), .035, p.name)
                    self.assertLess(min(map(abs, gaps)), .125, p.name)
                    self.assertGreater(min(gaps), -.15, p.name)
                surface.add(p)

    def test_cut_faces_are_closed(self):
        for k in (self.chicken, self.prawns, self.eggs):
            for p in k.parts[4:]:
                if p.name.startswith("酱汁底"):
                    continue
                edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)

    def test_diced_chicken_peanuts_and_chopped_chilli(self):
        meat = _parts(self.chicken, "鸡丁")
        nuts = _parts(self.chicken, "花生仁")
        chillies = _parts(self.chicken, "干辣椒段")
        self.assertGreaterEqual(len(meat), 28)
        self.assertGreaterEqual(len(nuts), 16)
        self.assertGreaterEqual(len(chillies), 7)
        self.assertGreaterEqual(len(_parts(self.chicken, "葱段")), 6)
        self.assertGreaterEqual(len(_parts(self.chicken, "椒籽")), 3)
        lips = np.vstack([p.verts for p in chillies])
        for seed in _parts(self.chicken, "椒籽"):
            distance = np.linalg.norm(lips-np.mean(seed.verts, axis=0), axis=1)
            self.assertLess(distance.min(), .055)
        self.assertLess(max(max(_span(p)) for p in nuts), np.median([max(_span(p)) for p in meat])*.74)
        for p in meat:
            self.assertGreater(min(_span(p)), .9)
            self.assertLess(max(_span(p)), 3.3)
            self.assertGreater(np.ptp(p.colors, axis=0)[1], 42)
            self.assertLess(p.rough, .4)
        for p in chillies:
            # 切成筒的椒皮，中间应为通孔（闭合网格的欧拉数为零）。
            self.assertEqual(len(p.verts)*2, len(p.faces))
            self.assertLess(np.median(p.colors, axis=0)[1], 70)

    def test_whole_prawns_bend_from_black_eye_to_fanned_tail(self):
        bodies = _parts(self.prawns, "带头对虾")
        eyes = _parts(self.prawns, "虾眼")
        fans = _parts(self.prawns, "尾扇")
        self.assertTrue(5 <= len(bodies) <= 12)
        self.assertEqual(len(eyes), len(bodies))
        self.assertEqual(len(fans), 3*len(bodies))
        for i, (body, eye) in enumerate(zip(bodies, eyes)):
            head = np.mean(eye.verts, axis=0)[:2]
            tail = np.mean(fans[3*i+1].verts, axis=0)[:2]
            dx, dy = tail - head
            self.assertGreater(hypot(dx, dy), 2.5)
            distance = (np.array(body.verts)[:, :2] - head) @ [dy, -dx] / hypot(dx, dy)
            self.assertGreater(np.max(abs(distance)), 2.3)
            self.assertLess(max(np.mean(eye.colors, axis=0)), 65)
            r, g, b = np.array(body.colors).T
            self.assertGreater(np.mean((r > 205) & (r-g > 65) & (g > b)), .34)
            self.assertGreater(np.ptp(g), 80)
            self.assertLess(body.rough, .32)

    def test_wedges_have_skin_cut_flesh_and_folded_egg_between(self):
        tomatoes = _parts(self.eggs, "番茄瓣")
        eggs = _parts(self.eggs, "嫩蛋")
        self.assertGreaterEqual(len(tomatoes), 7)
        self.assertGreaterEqual(len(eggs), 8)
        for p in tomatoes:
            self.assertGreater(max(_span(p)), 2.5)
            self.assertGreater(_span(p)[2], .85)
            r, g, b = np.array(p.colors).T
            self.assertGreater(np.mean((r > 190) & (g < 70)), .2)
            self.assertGreater(np.mean(g > 115), .04)
        for p in eggs:
            self.assertGreater(_span(p)[2], .65)
            self.assertGreater(np.median(p.colors, axis=0)[1], 164)
            self.assertGreater(np.ptp(p.colors, axis=0)[2], 64)
        self.assertGreaterEqual(sum(_has_fold(p) for p in eggs), len(eggs)*.75)

    def test_sauces_pool_only_on_ceramic(self):
        for k in (self.chicken, self.prawns, self.eggs):
            pools = [p for p in k.parts if p.name.startswith("酱汁底 · ")]
            self.assertEqual(len(pools), 1)
            pool, = pools
            self.assertAlmostEqual(min(z for x, y, z in pool.verts), 0.)
            self.assertTrue(.05 < _span(pool)[2] < .25)
            self.assertLess(pool.rough, .25)
            china, = _parts(k, "青釉 · 碟")
            self.assertLess(max(hypot(x, y) for x, y, z in pool.verts), _span(china)[0]*.389)
            self.assertGreater(min(_span(pool)[:2]), 11. if k is self.chicken else 12.)

    def test_egg_flaps_do_not_cut_through_the_lower_fold(self):
        for p in _parts(self.eggs, "嫩蛋"):
            self.assertFalse(_pierced(p))

    def test_egg_tips_clear_the_fold_after_l3_rounding(self):
        # 先按整盘的 TR01 坐标量化，再取回每片蛋。蛋褶很薄，不能逐片单独归一化。
        v, f = refine_tops(*from_kitchen(self.eggs))
        xyz = v[:, :3].astype("<f4").astype(float)
        _round_positions(xyz, f, 8192)
        china, = _parts(self.eggs, "青釉 · 碟")
        xyz *= _span(china)[0]
        offset = 0
        for i, p in enumerate(self.eggs.parts):
            size = len(p.verts) if p.smooth else 3*len(p.faces)
            if p.name == "嫩蛋":
                rounded = replace(p, verts=xyz[offset:offset+size])
                self.assertFalse(_pierced(rounded), f"分件 {i}")
            offset += size


if __name__ == "__main__":
    unittest.main()
