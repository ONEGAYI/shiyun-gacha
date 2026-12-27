"""穿柳泊席：可单独运行的镜头交接测试，不烘焙模型或出片。"""
import unittest

from PIL import Image, ImageChops
import numpy as np

if __package__:
    from . import skiff
else:
    import skiff


class Set:
    def __init__(self, dish=255):
        self.dish = dish
        self.calls = []

    def base(self, t, **camera):
        return Image.new("RGB", (540, 1200), (133, 110, 70))

    def final(self, seconds):
        self.calls.append(seconds)
        return Image.new("RGB", (540, 1200), (self.dish, 0, 25))


class Passage(unittest.TestCase):
    def test_opens_on_the_real_table_then_reaches_moving_water(self):
        stage = Set()
        first = skiff.render(0, stage)
        self.assertEqual(first, stage.base(0))
        through = skiff.render(3.6, stage)
        self.assertEqual((through.mode, through.size), ("RGB", (540, 1200)))
        self.assertGreater(np.asarray(through)[810:1050].std(), 20)
        brake = skiff.render(5.2, stage)
        self.assertGreater(np.asarray(ImageChops.difference(through, brake)).mean(), 12)
        self.assertEqual(through, skiff.render(3.6, stage))
        skiff.render(173 / 30, stage)
        self.assertEqual(stage.calls, [])

    def test_braking_keeps_the_swinging_bamboo_tag_in_view(self):
        # 船头甩向右方，不能在水幕升起前就把橙黄的竹牌甩出取景框。
        for frame in (156, 159, 162):
            with self.subTest(frame=frame):
                shot = skiff.render(frame / 30, Set())
                r, g, b = np.moveaxis(np.asarray(shot)[740:845, 410:530], -1, 0)
                self.assertGreater(np.count_nonzero((r > 225) & (g > 148) & (b < 130)), 450)

    def test_water_and_lotus_hide_the_cut_then_clear_the_dish(self):
        stage = Set()
        cut = skiff.render(5.8, stage)
        self.assertEqual(stage.calls, [0.])
        # 换底本身在切帧不可见；换底后必须真的散开，交还题签和盘沿。
        self.assertEqual(cut, skiff.render(5.8, Set(0)))
        full = Image.new("RGB", cut.size, "white")
        dark = Image.new("RGB", cut.size, "black")
        self.assertEqual(skiff.fan(full, 173 / 30), skiff.fan(dark, 173 / 30))
        window = (45, 155, 495, 925)
        for t in (6.37, 7.2, 8.4, 9.4 - 1 / 30):
            frame = skiff.render(t, stage)
            self.assertAlmostEqual(stage.calls[-1], t - 5.8)
            self.assertEqual(frame.crop(window), stage.final(t - 5.8).crop(window))


if __name__ == "__main__":
    unittest.main()
