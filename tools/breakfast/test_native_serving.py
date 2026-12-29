"""实模契约：python -B test_native_serving.py <WritePlates 输出目录>。日常 CI 无网格时跳过。"""
from math import hypot
import os
from pathlib import Path
from statistics import mean, median
import sys
import unittest

from recipes import MENU, dish


DEFAULT = Path(__file__).resolve().parents[2] / "app/build/exports/breakfast"
native = os.environ.get("SHIYUN_NATIVE_SHAPES")


class Serving(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if native is None and not (DEFAULT/"bun0.bin").is_file():
            raise unittest.SkipTest("未烘焙原生部件")
        cls.plates = {r.slug: dish(r, native or DEFAULT) for r in MENU if r.author == "native_dishes"}

    def test_bun_feet_follow_the_plate_and_have_room_to_slide(self):
        parts = self.plates["buns"].parts
        plate = next(p for p in parts if p.name == "青釉 · 碟")
        diameter = 2 * max(x for x, _, _ in plate.verts)
        # 由实物的承托面剖面取高度。TableService 落桌 +98 ms 的最大水平余动。
        slide = diameter * hypot(.014, .0105)
        section = [(x, z) for x, y, z in plate.verts if x >= 0 and y == 0]
        profile = list(reversed(section[section.index(max(section))+1:]))  # 跳过碟背

        def floor(r):
            for (a, ha), (b, hb) in zip(profile, profile[1:]):
                if r <= b:
                    return ha + (hb-ha)*(r-a)/(b-a)
            self.fail("包脚越过碟沿")

        for bun in (p for p in parts if p.name.startswith("鲜肉包")):
            with self.subTest(name=bun.name):
                foot = [(hypot(x, y), z) for x, y, z in bun.verts if z < 1.]
                self.assertLess(min(abs(z - floor(r)) for r, z in foot), .01)
                self.assertLessEqual(max(floor(r+slide) - z for r, z in foot), .001*diameter)

    def test_three_steamed_buns_have_full_shoulders_and_different_profiles(self):
        buns = [p for p in self.plates["buns"].parts if p.name.startswith("鲜肉包")]
        self.assertEqual(len(buns), 3)
        proportions = []
        for bun in buns:
            x, y, z = zip(*bun.verts)
            width = ((max(x)-min(x)) + (max(y)-min(y))) / 2
            height = max(z)-min(z)
            proportions.append(height/width)
            with self.subTest(name=bun.name):
                self.assertTrue(.58 < height/width < .755, height/width)
                # 发面包的肩仍有足够宽度，不是从包肚起就一路削成尖锥。
                shoulder = [a for a, _, h in bun.verts if .7*height < h < .8*height]
                self.assertGreater(max(shoulder)-min(shoulder), .74*width)
                skin = [r-b for (_, _, h), (r, _, b) in zip(bun.verts, bun.colors)
                        if .25*height < h < .5*height]
                self.assertLess(mean(skin), 34)  # 暖白的发面皮，不是烘烤过的黄皮
        self.assertGreater(max(proportions)-min(proportions), .045)

    def test_chopped_pork_spreads_over_the_custard_without_floating(self):
        pork = next(p for p in self.plates["custard"].parts if p.name == "肉末")
        # 按实际网格连通性拆出碎肉，不要求固定颗数或固定采样密度。
        adjacent = [set() for _ in pork.verts]
        for face in pork.faces:
            for i in face:
                adjacent[i].update(face)
        remaining = set(range(len(pork.verts)))
        radii, heights, fibers = [], [], []
        while remaining:
            pending = {remaining.pop()}
            chunk = []
            while pending:
                i = pending.pop()
                chunk.append(pork.verts[i])
                pending.update(adjacent[i] & remaining)
                remaining.difference_update(adjacent[i])
            xs, ys, zs = zip(*chunk)
            self.assertTrue(-.08 < min(zs) <= 0 < max(zs))
            cx, cy = mean(xs), mean(ys)
            radii.append(hypot(cx, cy))
            heights.append(max(zs))
            # 平面主轴的标准差之比大于 2 时，两个特征值之差大于和的 3/5。
            # 不论摆放方向都要读到短纤维，不能是一碗长宽相仿的圆豆。
            xx = sum((x-cx)**2 for x in xs)
            yy = sum((y-cy)**2 for y in ys)
            xy = sum((x-cx)*(y-cy) for x, y, _ in chunk)
            fibers.append(hypot(xx-yy, 2*xy) > .6*(xx+yy))
        # 肉末聚在酱心，四周零散短茬与中间的肉团应有明显大小差别。
        self.assertGreater(median(radii), 2.)
        self.assertLess(max(radii), 6.)
        self.assertGreater(max(heights), 1.)
        self.assertLess(median(heights), .65 * max(heights))
        self.assertGreater(mean(fibers), .25)
        tops = [g for (_, _, h), (_, g, _) in zip(pork.verts, pork.colors) if h > .25]
        self.assertGreater(mean(tops), 94)

    def test_silky_egg_stays_light_and_level_beyond_the_soy_pool(self):
        egg = next(p for p in self.plates["custard"].parts if p.name == "蒸蛋")
        surface = [(hypot(x, y), h, g, b) for (x, y, h), (_, g, b) in zip(egg.verts, egg.colors)]
        outer = [(h, g, b) for r, h, g, b in surface if 6 < r < 7.8]
        heights, greens, blues = zip(*outer)
        self.assertLess(max(heights)-min(heights), .02)
        self.assertGreater(mean(greens), 220)
        self.assertTrue(100 < mean(blues) < 149, mean(blues))
        # 肉末外一圈，既能看到流开的褐色酱汁，也有露底的蛋面。
        gravy = [g < 145 for r, _, g, _ in surface if 3.5 < r < 5]
        self.assertTrue(.35 < mean(gravy) < .9, mean(gravy))
        center = [h for r, h, _, _ in surface if r < 2]
        self.assertTrue(.01 < mean(center) - mean(heights) < .08)  # 浅浅一层汁


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        native = Path(sys.argv.pop(1))
    unittest.main()
