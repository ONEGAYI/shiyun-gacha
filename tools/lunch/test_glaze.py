"""釉里行舟：用两种截然不同的底色检验遮挡和交片时刻。"""
import unittest

from PIL import Image, ImageStat

if __package__:
    from . import glaze
else:
    import glaze


class Stage:
    def __init__(self, plate):
        self.plate = plate
        self.reveals = []
        self.bowls = []

    def base(self, t, **camera):
        return Image.new("RGB", (540, 1200), "#39685a")

    def bowl(self, image, x, y, width, **camera):
        self.bowls.append((width, camera["pitch"]))

    def horizon(self, t, **camera):
        return Image.new("RGB", (540, 1200), "#90c894")

    def final(self, s):
        self.reveals.append(s)
        return Image.new("RGB", (540, 1200), self.plate)


class GlazeShot(unittest.TestCase):
    def setUp(self):
        self.stage = Stage("#ff0099")

    def test_enters_from_lunch_and_seeks_without_history(self):
        frame = glaze.render(2.25, self.stage)
        self.assertEqual((frame.size, frame.mode), ((540, 1200), "RGB"))
        self.assertEqual(glaze.render(0, self.stage).tobytes(), self.stage.base(0).tobytes())
        self.assertEqual(frame.tobytes(), glaze.render(2.25, self.stage).tobytes())
        self.assertFalse(self.stage.reveals)

    def test_bridge_casts_a_moving_shadow_over_the_canal(self):
        def skylight(t):
            roof = glaze.render(t, self.stage).crop((45, 30, 495, 270))
            return ImageStat.Stat(roof.convert("L")).mean[0]

        tunnel = skylight(3.82)
        self.assertGreater(min(skylight(2.32), skylight(4.6)) - tunnel, 45)

    def test_camera_lowers_to_the_bowl_before_the_canal_fills_the_frame(self):
        glaze.render(.41, self.stage)
        glaze.render(1.08, self.stage)
        (start_width, start_pitch), (end_width, end_pitch) = self.stage.bowls
        self.assertGreater(end_width, start_width)
        self.assertLess(end_pitch, start_pitch)
        self.assertFalse(self.stage.reveals)

    def test_water_hides_the_cut_and_clears_plate_and_title_before_landing(self):
        glaze.render(176/30, self.stage)
        self.assertFalse(self.stage.reveals)
        curtain = glaze.render(5.9, self.stage)
        self.assertEqual(self.stage.reveals, [0.])
        self.assertEqual(curtain.tobytes(), glaze.render(5.9, Stage("#001122")).tobytes())
        clear = glaze.render(6.48, self.stage)
        self.assertAlmostEqual(self.stage.reveals[-1], .58)
        for area in ((45, 155, 495, 410), (75, 500, 465, 900)):
            region = clear.crop(area)
            self.assertEqual(region.getcolors(), [(region.width*region.height, (255, 0, 153))])
        last = glaze.render(9.17, self.stage)
        self.assertAlmostEqual(self.stage.reveals[-1], 3.27)
        self.assertEqual(last.crop((0, 0, 540, 930)).getcolors(), [(540*930, (255, 0, 153))])


if __name__ == "__main__":
    unittest.main()
