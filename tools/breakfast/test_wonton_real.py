"""用实际尺寸与俯视投影检查两碗面食，不依赖网格行列数。"""
from math import cos, dist, hypot, pi
from statistics import mean, median
import unittest

from recipes import MENU, dish


def inner_clearance(parts, depth):
    # Kitchen.bowl 的口径 17 cm，先按 64 边形的内接圆留出瓷壁。
    # 水面以下至 -0.34 个碗深，内半径随深度从 0.922 R 线性收至 0.858 R。
    slope = (.922-.858)*8.5/(.34*depth)
    return min((.922*8.5 + slope*min(z,0))*cos(pi/64) - hypot(x,y)
               for p in parts for x,y,z in p.verts)


class HotNoodleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = dish(next(r for r in MENU if r.slug == "hot_noodles"))
        cls.strands = [p for p in cls.kitchen.parts if p.name == "芝麻酱碱面"]

    def test_local_turns_break_up_the_outer_rings(self):
        # 外圈也应有小团回折，不能全由横跨大半碗的平行线圈包住。
        sectors = set()
        for p in self.strands:
            x, y, z = zip(*p.verts)
            cx, cy = (min(x)+max(x))/2, (min(y)+max(y))/2
            short, long = sorted((max(x)-min(x), max(y)-min(y)))
            if max(z) > .65 and hypot(cx, cy) > 3 and 1 < short <= long < 6:
                sectors.add((cx > 0, cy > 0))
        self.assertGreaterEqual(len(sectors), 3)

    def test_sesame_coat_has_both_gold_and_toasted_patches(self):
        # 上层挂芝麻酱，要有亮麦色也有较深的酱痕，不能整碗像红汤面。
        coat = [rgb for p in self.strands for (_,_,z),rgb in zip(p.verts, p.colors) if z > .8]
        self.assertGreater(median(g for r,g,b in coat), 125)
        self.assertGreater(sum(r > 210 and g > 158 for r,g,b in coat), len(coat)*.15)
        self.assertGreater(sum(g < 130 for r,g,b in coat), len(coat)*.08)

    def test_pickles_include_thin_irregular_cuts_not_just_cubes(self):
        cuts = [p for p in self.kitchen.parts if p.name == "腌萝卜丁"]
        strips = 0
        for p in cuts:
            # 按距切片中心最近的表皮估厚，斜搭在面上也不能把倾角算作厚度。
            center = tuple(map(mean, zip(*p.verts)))
            thickness = 2*min(dist(a,center) for a in p.verts)
            length = max(dist(a,b) for a in p.verts for b in p.verts)
            if length > .8 and length > 2.2*thickness:
                strips += 1
        self.assertGreater(strips, .33*len(cuts))

    def test_sprinkles_do_not_stack_high_above_the_noodles(self):
        peak = max(z for p in self.strands for _,_,z in p.verts)
        for p in self.kitchen.parts:
            if p.name in ("腌萝卜丁", "葱花", "红椒", "白芝麻"):
                self.assertLess(max(z for _,_,z in p.verts), peak + 1.1, p.name)

    def test_ends_clear_the_sloping_china_at_the_landing_slide(self):
        # TableService.settle 落桌后 98 ms 的惯性为 0.0175 盘径，约 3 mm。
        self.assertGreater(inner_clearance(self.strands, 6.2), .30)


class WontonTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = dish(next(r for r in MENU if r.slug == "wontons"))
        cls.broth = next(p for p in cls.kitchen.parts if p.name == "浅金汤")
        cls.waterline = median(z for _, _, z in cls.broth.verts)
        cls.skins = [p for p in cls.kitchen.parts if p.name == "鲜肉小馄饨"]

    def test_parcels_rest_in_the_broth_not_balanced_on_top(self):
        self.assertGreaterEqual(len(self.skins), 6)
        for skin in self.skins:
            heights = [z - self.waterline for _, _, z in skin.verts]
            # 肉兜至少有四成高度浸在汤中，不让皮角竖得比整颗肉馅还高。
            bottom, top = min(heights), max(heights)
            self.assertLess(bottom, -.5)
            self.assertGreater(top, .25)
            self.assertLess(top / (top - bottom), .60)
            self.assertLess(top, 1.25)

    def test_submerged_corners_clear_the_china_during_landing(self):
        self.assertGreater(inner_clearance(self.skins, 6.), .30)

    def test_visible_belly_shows_pork_under_a_paler_fold(self):
        # 从上方看露出汤面的皮。按投影面积计，不能靠几个粉点冒充馅心，
        # 也不能整颗涂粉；TR01 面皮柔光还会把色差冲淡近一半。
        for skin in self.skins:
            visible = filling = folds = 0.
            for face in skin.faces:
                (x, y, z), (a, b, c), (u, v, w) = (skin.verts[i] for i in face)
                area = (a-x)*(v-y) - (u-x)*(b-y)
                if area <= 0 or z+c+w < 3*self.waterline:
                    continue
                r, g, blue = (sum(channel)/3 for channel in zip(*(skin.colors[i] for i in face)))
                visible += area
                if r-g > 45 and g-blue < 40:
                    filling += area
                elif r-g < 24 and blue > 160:
                    folds += area
            self.assertGreater(filling, .09*visible)
            self.assertGreater(folds, .25*visible)

    def test_clear_broth_has_small_ripples_away_from_the_rim(self):
        inside = [z for x, y, z in self.broth.verts if hypot(x, y) < 7]
        self.assertGreater(max(inside)-min(inside), .01)
        self.assertLess(max(inside)-min(inside), .10)
        # 清汤保留浅金色，不是一整层橙黄浓浆。
        warmth = median(r-b for r, g, b in self.broth.colors)
        self.assertTrue(20 < warmth < 90, warmth)

    def test_garnish_reaches_from_a_fold_back_to_the_water(self):
        for name in ("蛋皮丝", "紫菜"):
            strips = [p for p in self.kitchen.parts if p.name == name]
            heights = [[z-self.waterline for _, _, z in p.verts] for p in strips]
            self.assertTrue(any(max(h) > .46 and min(h) < .05 for h in heights), name)
        for p in self.kitchen.parts:
            if p.name in ("蛋皮丝", "紫菜", "葱花", "香油花"):
                self.assertLess(max(hypot(x, y) for x, y, _ in p.verts), 7.7, p.name)


if __name__ == "__main__":
    unittest.main()
