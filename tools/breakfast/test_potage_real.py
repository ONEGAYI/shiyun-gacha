"""汤粥配方：按厘米检查分切、浸没和挂汁，取样用成品三角面而非造型函数。"""
from collections import defaultdict
from math import floor, hypot
from statistics import mean, median
import unittest

from recipes import MENU, dish


def _surface(part):
    # 按一厘米的小格找投影三角形，以免每颗米花遍历整碗。
    cells = defaultdict(list)
    for face in part.faces:
        tri = [part.verts[i] for i in face]
        xs, ys, _ = zip(*tri)
        for i in range(floor(min(xs)), floor(max(xs)) + 1):
            for j in range(floor(min(ys)), floor(max(ys)) + 1):
                cells[i, j].append(tri)

    def height(x, y):
        for (a, b, c), (d, e, f), (g, h, k) in cells[floor(x), floor(y)]:
            area = (d-a)*(h-b) - (g-a)*(e-b)
            if not area:
                continue
            u = ((x-a)*(h-b) - (y-b)*(g-a)) / area
            v = ((d-a)*(y-b) - (e-b)*(x-a)) / area
            if min(u, v, 1-u-v) >= -1e-8:
                return c + u*(f-c) + v*(k-c)
        raise AssertionError(f"配料超出液面：{x:.3f}, {y:.3f}")

    return height


def _span(part):
    xs, ys, _ = zip(*part.verts)
    return max(max(xs)-min(xs), max(ys)-min(ys))


class Potage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parts = defaultdict(list)
        for recipe in MENU:
            if recipe.slug in ("congee", "hulatang"):
                for part in dish(recipe).parts:
                    cls.parts[part.name].append(part)
        cls.level = {name: _surface(cls.parts[name][0]) for name in ("米糜", "胡椒汤")}

    def exposure(self, name, liquid, dx=0., dy=0.):
        level = self.level[liquid]
        self.assertTrue(self.parts[name], name)
        heights = []
        for p in self.parts[name]:
            dz = [z-level(x+dx, y+dy) for x, y, z in p.verts]
            self.assertLess(min(dz), 0, f"{name} 离开液面")
            heights.append(max(dz))
        return heights

    def test_mobile_ingredients_still_touch_the_soup_as_the_bowl_lands(self):
        # TableService.settle 落桌后 98 ms 的最大惯性；把 TR01 位移转回厨房厘米。
        for side in (-1, 1):
            a, b = side*.014, -.0105
            scale = 17.6/hypot(1, .11)
            dx, dy = (a+.11*b)*scale, (.11*a-b)*scale
            for liquid, names in [("米糜", ("皮蛋凝冻", "皮蛋碎角", "瘦肉丝", "小葱圈", "开花米粒")),
                                  ("胡椒汤", ("手撕面筋", "卷边木耳", "海带丝", "豆皮丝", "酱牛肉片", "熟花生", "碎胡椒"))]:
                for name in names:
                    with self.subTest(side=side, name=name):
                        self.exposure(name, liquid, dx, dy)

    def test_century_egg_is_chopped_with_amber_edges_and_ink_green_cuts(self):
        cuts = self.parts["皮蛋凝冻"]
        # 17.6 cm 碗里是能一匙舀起的小块，不再是整颗蛋的纵切半圆。
        self.assertLess(max(map(_span, cuts)), 3)
        self.assertGreaterEqual(sum(h > .12 for h in self.exposure("皮蛋凝冻", "米糜")), 4)
        colors = [rgb for name in self.parts if name.startswith("皮蛋")
                  for p in self.parts[name] for (x, y, z), rgb in zip(p.verts, p.colors)
                  if z > self.level["米糜"](x, y)]
        self.assertGreater(mean(r > 1.45*g and g > 1.35*b and r > 115 for r, g, b in colors), .05)
        self.assertGreater(mean(g > r+5 and g > b and g < 135 for r, g, b in colors), .05)

    def test_pork_splits_into_short_fibres_and_rice_melts_into_congee(self):
        pork = self.exposure("瘦肉丝", "米糜")
        self.assertGreater(max(pork), .16)
        self.assertLess(min(pork), .12)
        self.assertLess(median(map(_span, self.parts["肉丝肌理"])),
                        .8*median(map(_span, self.parts["瘦肉丝"])))
        grains = self.exposure("开花米粒", "米糜")
        # 米花大多露出不到一毫米；允许少数深埋或在米团上凸起。
        self.assertGreater(mean(0 < h < .1 for h in grains), .75)

    def test_thick_broth_climbs_around_the_food_and_hides_most_of_the_strips(self):
        broth, rice = self.parts["胡椒汤"][0], self.parts["米糜"][0]
        self.assertLess(broth.rough, rice.rough)
        self.assertGreater(median(r/g for r, g, _ in broth.colors), 2.)
        level = self.level["胡椒汤"]
        quiet = [z for x, y, z in broth.verts if 7 < hypot(x, y) < 7.7]
        for name in ("手撕面筋", "卷边木耳", "海带丝", "酱牛肉片", "熟花生"):
            with self.subTest(name=name):
                heights = self.exposure(name, "胡椒汤")
                self.assertGreaterEqual(sum(h > .06 for h in heights), 2)
                if name in ("手撕面筋", "卷边木耳"):
                    self.assertGreater(max(heights), .25)
                    contact = [level(x, y) for p in self.parts[name] for x, y, z in p.verts if z > .1]
                    self.assertGreater(mean(contact)-median(quiet), .04)
                else:
                    self.assertLess(median(heights), .25)


if __name__ == "__main__":
    unittest.main()
