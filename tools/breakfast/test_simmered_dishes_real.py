"""炖菜和汤：用实模竖投影测厚、找承托，按落桌时的最大滑移量留出瓷壁。"""

from collections import defaultdict
from math import cos, floor, hypot, pi
from statistics import mean, median
import unittest

from kitchen import Kitchen
from simmered_dishes import pickled_fish, potato_beef, seaweed_egg_soup


def _cut(part):
    # 同向闭合表面的有向体积 / 朝上投影面积，即竖切穿过一层食材的平均厚度。
    area = volume = 0.
    for face in part.faces:
        (x, y, z), (a, b, c), (u, v, w) = (part.verts[i] for i in face)
        twice = (a-x)*(v-y) - (b-y)*(u-x)
        volume += twice*(z+c+w)/3
        area += max(0., twice)
    return area/2, volume/area


def _support(parts):
    """在下面的网格上找真实接触点，不把相交的包围盒当作落底。"""
    cells = defaultdict(list)
    for part in parts:
        for f in part.faces:
            tri = [part.verts[i] for i in f]
            xx, yy, _ = zip(*tri)
            for i in range(floor(min(xx)), floor(max(xx))+1):
                for j in range(floor(min(yy)), floor(max(yy))+1):
                    cells[i, j].append(tri)

    def rests(part):
        for x, y, z in part.verts:
            for (a, b, c), (d, e, f), (g, h, k) in cells[floor(x), floor(y)]:
                det = (d-a)*(h-b) - (g-a)*(e-b)
                if det < 1e-9:
                    continue
                u = ((x-a)*(h-b)-(y-b)*(g-a))/det
                v = ((d-a)*(y-b)-(e-b)*(x-a))/det
                if min(u, v, 1-u-v) >= -1e-7 and abs(c+u*(f-c)+v*(k-c)-z) < .09:
                    return True
        return False
    return rests


class SimmeredDishes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bowls = {}
        for recipe in (potato_beef, pickled_fish, seaweed_egg_soup):
            k = Kitchen()
            recipe(k)
            k.validate()
            cls.bowls[recipe] = k.parts

    def test_sliding_food_clears_the_sloped_bowl_wall(self):
        for recipe, parts in self.bowls.items():
            with self.subTest(recipe=recipe.__name__):
                bowl = next(p for p in parts if p.name == "青釉 · 碗")
                radius = max(x for x, _, _ in bowl.verts)
                soup = next(p for p in parts if p.name.startswith(("汤底 ·", "酱汁底 ·")))
                level = median(z for _, _, z in soup.verts)
                depth = level-min(z for _, _, z in bowl.verts)
                self.assertAlmostEqual(max(hypot(x, y) for x, y, _ in soup.verts),
                                       .922*radius, delta=.06)
                # Kitchen.bowl 内壁的上段从 .922R 缩至 .858R，按 64 边形的内接圆检验。
                slip = 2*radius*hypot(.014, .0105)
                for part in parts:
                    if part is soup or part.name in ("青釉 · 碗", "靛青线", "描金口", "青弦纹", "香油花"):
                        continue
                    for x, y, z in part.verts:
                        below = max(0., level-z)
                        self.assertLess(below, .34*depth, part.name)
                        inside = (.922-.064*below/(.34*depth))*radius*cos(pi/64)
                        self.assertLess(hypot(x, y)+slip, inside, part.name)

    def test_toppings_and_upper_chunks_have_support(self):
        for recipe, parts in self.bowls.items():
            soup = next(p for p in parts if p.name.startswith(("汤底 ·", "酱汁底 ·")))
            bottom = min(z for _, _, z in soup.verts)
            immersed, raised, toppings = [], [], []
            for p in parts:
                if p.name in ("青釉 · 碗", "靛青线", "描金口", "青弦纹") or p is soup:
                    continue
                if min(z for _, _, z in p.verts) < bottom:
                    immersed.append(p)
                elif p.name in ("葱段", "干辣椒", "花椒"):
                    toppings.append(p)
                else:
                    raised.append(p)
            self.assertTrue(immersed)
            if recipe is potato_beef:
                self.assertGreaterEqual(len(raised), 2)
            for top, lower in ((raised, immersed), (toppings, immersed+raised)):
                rests = _support(lower)
                for p in top:
                    self.assertTrue(rests(p), f"{recipe.__name__} 悬空：{p.name} {p.verts[0]}")

    def test_braised_chunks_have_distinct_cuts_and_glaze(self):
        parts = self.bowls[potato_beef]
        meat = [p for p in parts if p.name == "牛腩"]
        wedges = [p for p in parts if p.name == "滚刀土豆"]
        for group in (meat, wedges):
            self.assertGreaterEqual(len(group), 6)
            area, thickness = zip(*map(_cut, group))
            self.assertGreater(median(area), 4)
            self.assertGreater(median(thickness), 1.2)
            self.assertLess(median(p.rough for p in group), .4)
        self.assertGreater(median(g for p in wedges for _, g, _ in p.colors), 125)
        self.assertLess(median(g for p in meat for _, g, _ in p.colors), 95)
        # 有深棕肌肉，也要有较浅的筋膜，而不是平涂肉块。
        self.assertGreater(mean(g > 105 for p in meat for _, g, _ in p.colors), .05)
        self.assertGreaterEqual(sum(p.name == "葱段" for p in parts), 4)

    def test_fish_is_sliced_thin_and_curled_with_dark_skin(self):
        parts = self.bowls[pickled_fish]
        fish = [p for p in parts if p.name == "鱼片"]
        self.assertGreaterEqual(len(fish), 8)
        area, thickness = zip(*map(_cut, fish))
        self.assertGreater(median(area), 6.)
        self.assertTrue(.2 < median(thickness) < .7)
        self.assertGreater(median(max(z for _, _, z in p.verts)-min(z for _, _, z in p.verts)
                                  for p in fish), .95)
        colors = [rgb for p in fish for rgb in p.colors]
        self.assertGreater(mean(min(rgb) > 185 for rgb in colors), .45)
        self.assertGreater(mean(max(rgb) < 130 for rgb in colors), .03)
        self.assertTrue({"酸菜叶", "酸菜梗", "干辣椒", "花椒"}.issubset(p.name for p in parts))

    def test_papery_seaweed_and_light_egg_wisps_break_the_surface(self):
        parts = self.bowls[seaweed_egg_soup]
        soup = next(p for p in parts if p.name.startswith("汤底 ·"))
        level = median(z for _, _, z in soup.verts)
        self.assertTrue(25 < median(r-b for r, _, b in soup.colors) < 100)
        for name in ("紫菜", "蛋花"):
            pieces = [p for p in parts if p.name == name]
            self.assertGreaterEqual(len(pieces), 12)
            area, thickness = zip(*map(_cut, pieces))
            self.assertTrue(.01 < median(thickness) < .16)
            self.assertGreater(max(area), 2*min(area))
            heights = [max(z for _, _, z in p.verts)-level for p in pieces]
            self.assertTrue(.08 < median(heights) < .45)
            self.assertLess(max(heights), .75)
            visible = [rgb for p in pieces for (_, _, z), rgb in zip(p.verts, p.colors) if z > level]
            if name == "紫菜":
                self.assertLess(median(g for _, g, _ in visible), 95)
            else:
                self.assertGreater(median(g for _, g, _ in visible), 180)
                self.assertGreater(median(r-b for r, _, b in visible), 50)

    def test_clear_soup_leaves_light_water_between_the_ingredients(self):
        parts = self.bowls[seaweed_egg_soup]
        soup = next(p for p in parts if p.name.startswith("汤底 ·"))
        # 把整片（含没入汤中的部分）都计入占用，仍应至少留出六成汤面。
        cover = sum(_cut(p)[0] for p in parts if p.name in ("紫菜", "蛋花"))
        self.assertTrue(.2 < cover/_cut(soup)[0] < .4, cover/_cut(soup)[0])
        self.assertGreater(median(b for _, _, b in soup.colors), 173)
        self.assertGreater(mean(g > 198 for _, g, _ in soup.colors), .85)

    def test_only_the_thin_edges_rise_above_the_clear_broth(self):
        parts = self.bowls[seaweed_egg_soup]
        level = median(z for p in parts if p.name.startswith("汤底 ·") for _, _, z in p.verts)
        for name in ("紫菜", "蛋花"):
            with self.subTest(name=name):
                pieces = [p for p in parts if p.name == name]
                heights = [max(z for _, _, z in p.verts)-level for p in pieces]
                self.assertLess(median(heights), .16)
                self.assertLess(max(heights), .25)
                area, thickness = zip(*map(_cut, pieces))
                self.assertLess(median(thickness), .045)
                if name == "紫菜":
                    self.assertLess(median(area), 1.65)
                else:
                    # 投影面积除以包围盒长边，限制蛋花的平均宽度而非个别散开的絮尖。
                    spans = [max(max(axis)-min(axis) for axis in zip(*p.verts)) for p in pieces]
                    self.assertLess(median(a/d for a, d in zip(area, spans)), .37)


if __name__ == "__main__":
    unittest.main()
