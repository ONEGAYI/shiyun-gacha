"""检查实际成盘的切口、折法和承托；尺寸沿用 Kitchen 的厘米制。"""
from collections import Counter
from math import dist, hypot
from statistics import median
import unittest

from recipes import MENU, dish


def _plate(slug):
    return dish(next(row for row in MENU if row.slug == slug)).parts


def _cuts(parts, x, y):
    """竖直剖针穿过表面的高度，不依赖网格采样密度和顶点顺序。"""
    heights = set()
    for part in parts:
        for i, j, k in part.faces:
            (a, b, h), (c, d, m), (e, f, n) = part.verts[i], part.verts[j], part.verts[k]
            if (x < a and x < c and x < e) or (x > a and x > c and x > e):
                continue
            area = (c-a)*(f-b) - (d-b)*(e-a)
            if abs(area) < 1e-9:
                continue
            u = ((x-a)*(f-b) - (y-b)*(e-a))/area
            v = ((y-b)*(c-a) - (x-a)*(d-b))/area
            if min(u, v, 1-u-v) >= -1e-8:
                heights.add(round(h + u*(m-h) + v*(n-h), 5))
    return sorted(heights)


class Griddle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mo = _plate("roujiamo")
        cls.bing = _plate("jianbing")

    def test_bread_opens_in_front_and_stays_joined_behind(self):
        bread = [p for p in self.mo if p.name.startswith("白吉馍")]
        for x in (-2.3, .2, 2.6):
            back = _cuts(bread, x, 4.7)
            front = _cuts(bread, x, -5.1)
            self.assertEqual(len(back), 2, back)
            self.assertEqual(len(front), 4, front)
            self.assertGreater(front[2]-front[1], 1.35)

    def test_meat_spills_out_of_the_mouth_not_the_whole_rim(self):
        meat = [p for p in self.mo if p.name.startswith(("卤肉", "肥膘", "腊汁肉"))]
        rim = [(x, y) for p in meat for x, y, _ in p.verts if hypot(x, y) > 7]
        self.assertTrue(rim)
        self.assertLess(max(y for x, y in rim), 2)
        self.assertLess(min(y for x, y in rim), -7.4)
        self.assertGreater(max(x for x, y in rim)-min(x for x, y in rim), 10)
        # 手撕时一束肉丝能跨过原来一粒肉丁，不是仅在小块上刻几条短线。
        fibers = [p for p in meat if "丝" in p.name]
        self.assertTrue(fibers)
        lengths = [max(dist(a, b) for a in p.verts for b in p.verts) for p in fibers]
        self.assertGreater(median(lengths), 1.25)

    def test_both_crepes_have_a_thin_overlapping_flap(self):
        wrappers = [p for p in self.bing if p.name == "饼皮摊蛋"]
        self.assertEqual(len(wrappers), 2)
        for p in wrappers:
            xs, ys, _ = zip(*p.verts)
            cx, cy = .5*(min(xs)+max(xs)), .5*(min(ys)+max(ys))
            # 断面穿过底、内折和外搭三层薄皮，每层都有厚度。
            slices = [_cuts([p], cx+dx, cy+.31) for dx in (-1.7, -.8, .1, 1., 1.9)]
            overlaps = [h for h in slices if len(h) == 6]
            self.assertGreaterEqual(len(overlaps), 2, slices)
            for h in overlaps:
                self.assertTrue(all(.04 < hi-lo < .16 for lo, hi in zip(h[::2], h[1::2])), h)

    def test_rolls_are_staggered_and_supported(self):
        lower, upper = sorted((p for p in self.bing if p.name == "饼皮摊蛋"),
                              key=lambda p: min(z for _, _, z in p.verts))
        self.assertAlmostEqual(min(z for _, _, z in lower.verts), 0., delta=.02)
        self.assertGreater(min(z for _, _, z in upper.verts), 1.)
        # 从盘上取一组共同投影点，不能只比包围盒，让上半张实际悬空。
        gaps = []
        for x in range(-4, 5):
            for y in (-2.5, -1., .5, 1.5, 2.5):
                lo = _cuts([lower], x, y)
                hi = _cuts([upper], x, y)
                if lo and hi:
                    gaps.append(hi[0]-lo[-1])
        self.assertTrue(gaps)
        self.assertGreater(min(gaps), -.03)
        self.assertLess(min(gaps), .11)

    def test_food_has_closed_outward_surfaces(self):
        for part in self.mo + self.bing:
            if part.name in ("青釉 · 碟", "描金口", "靛青线", "青弦纹"):
                continue
            edges = Counter()
            volume = 0
            for i, j, k in part.faces:
                edges.update(((i, j), (j, k), (k, i)))
                (x, y, z), (a, b, c), (d, e, f) = part.verts[i], part.verts[j], part.verts[k]
                volume += x*(b*f-c*e) + y*(c*d-a*f) + z*(a*e-b*d)
            self.assertTrue(all(n == edges[j, i] == 1 for (i, j), n in edges.items()), part.name)
            self.assertGreater(volume, 0, part.name)

    def test_mobile_food_clears_the_plate_during_the_slide(self):
        # 盘径 20 cm；最大惯性偏移量为 hypot(.014, .0105) 个盘径。
        for parts in (self.mo, self.bing):
            plate = next(p for p in parts if p.name == "青釉 · 碟")
            # 同半径上同时有碟内壁和外壁，取较高的内壁。
            wall = {}
            for x, y, z in plate.verts:
                if 0 <= x <= 9.31 and abs(y) < 1e-7 and z >= 0:
                    wall[x] = max(z, wall.get(x, 0.))
            profile = sorted(wall.items())
            for p in parts:
                if p is plate or p.name in ("描金口", "靛青线", "青弦纹"):
                    continue
                for x, y, z in p.verts:
                    r = hypot(x, y) + .35
                    if r > 7.8:
                        self.assertLess(r, profile[-1][0], p.name)
                        (a, h), (b, j) = next((a, b) for a, b in zip(profile, profile[1:])
                                              if a[0] <= r <= b[0])
                        z -= h + (j-h)*(r-a)/(b-a)
                    self.assertGreaterEqual(z, -.005, (p.name, r, z))


if __name__ == "__main__":
    unittest.main()
