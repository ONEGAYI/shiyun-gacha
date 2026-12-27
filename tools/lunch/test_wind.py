"""离线午餐镜头的帧契约，使用纯色片场区分交接两侧。"""
import unittest

from PIL import Image, ImageChops

if __package__:
    from . import wind
else:
    import wind


class Studio:
    def __init__(self, color=(15, 61, 69)):
        self.color = color
        self.calls = []

    def base(self, t, **camera):
        self.calls.append(("base", t))
        return Image.new("RGB", (540, 1200), self.color)

    def final(self, s):
        self.calls.append(("final", s))
        return Image.new("RGB", (540, 1200), self.color)


class WindTest(unittest.TestCase):
    def test_bookends_use_the_common_set_and_dish_clock(self):
        studio = Studio()
        for t, source, clock in [(0, "base", 0), (6.28, "final", .58), (8.76, "final", 3.06)]:
            im = wind.render(t, studio)
            self.assertEqual((im.mode, im.size), ("RGB", (540, 1200)))
            self.assertEqual(im.getextrema(), tuple((x, x) for x in studio.color))
            self.assertEqual(studio.calls[-1][0], source)
            self.assertAlmostEqual(studio.calls[-1][1], clock)

    def test_lattice_opens_onto_sunlit_water(self):
        studio = Studio((202, 218, 196))
        def shaded_area(t):
            aperture = wind.render(t, studio).crop((50, 280, 490, 900))
            return sum(aperture.convert("L").histogram()[:125])

        self.assertGreater(shaded_area(.56) - shaded_area(1.14), 40000)

    def test_wave_carries_multiple_red_plaques_across_the_corridor(self):
        # 在无朱色的母景上沿一条水平线数独立牌身，取不同拍点，
        # 防止只有一块牌在画面中心轮播。
        studio = Studio()
        for t in (2.08, 3.32):
            frame = wind.render(t, studio)
            runs = []
            for y in range(310, 581, 30):
                pixels = frame.crop((0, y, 540, y+1)).getdata()
                red = "".join("r" if r > g*1.7 and r > b*1.65 and r > 95 else " "
                              for r, g, b in pixels)
                runs.append(sum(len(s) > 24 for s in red.split()))
            self.assertGreaterEqual(max(runs), 3)

    def test_the_same_plaque_completely_masks_the_change_of_set(self):
        black, white = Studio((0, 0, 0)), Studio((255, 255, 255))
        for frame in (170, 171, 172):
            covered = wind.render(frame/30, black)
            other = wind.render(frame/30, white)
            self.assertEqual(black.calls[-1][0], "base" if frame == 170 else "final")
            self.assertTrue(covered.tobytes() == other.tobytes(), f"F{frame}: 漏底")
            self.assertGreater(covered.getextrema()[0][1] - covered.getextrema()[0][0], 45)

    def test_sun_and_shadow_run_across_the_table_on_the_beat(self):
        studio = Studio((150, 169, 151))
        table = (0, 905, 540, 1190)
        first = wind.render(2.56, studio).crop(table)
        next_beat = wind.render(2.67, studio).crop(table)
        diff = ImageChops.difference(first, next_beat).convert("L")
        self.assertGreater(sum(diff.histogram()[20:]), 8000)
        self.assertTrue(first.tobytes() == wind.render(2.56, studio).crop(table).tobytes())


if __name__ == "__main__":
    unittest.main()
