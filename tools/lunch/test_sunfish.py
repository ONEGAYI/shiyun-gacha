"""只替换母景，实画光鱼和倾光遮挡。可用 python -B tools/lunch/test_sunfish.py。"""
import unittest

if __package__:
    from .sunfish import render
else:
    from sunfish import render

from PIL import Image


class Stage:
    def __init__(self, table=(18, 62, 69), result=(123, 57, 29)):
        self.table, self.result = table, result
        self.camera = None
        self.spoons = []
        self.results = []

    def base(self, t, *, pan=0., tilt=0., zoom=1., bowl=True, spoon=True,
             props=True, blur=0.):
        self.camera = pan, tilt, zoom
        if spoon:
            self.spoons.append((417., 910., -55., 0.))
        return Image.new("RGB", (540, 1200), self.table)

    def spoon(self, im, x, y, length=180., angle=-55., pitch=42., roll=0., lift=0.):
        # 反解镜头运动，确保追逐和重心压低是匙本身在动。
        pan, tilt, zoom = self.camera or (0., 0., 1.)
        self.spoons.append((270+(x-270-pan)/zoom, 700+(y-700-tilt)/zoom,
                            angle, lift/zoom))

    def horizon(self, t):
        return Image.new("RGB", (540, 1200), (45, 95, 120))

    def bowl(self, im, x, y, width, pitch, yaw):
        im.paste((50, 60, 80), (0, 0, 540, round(y+width*.325)))

    def final(self, s):
        self.results.append(s)
        return Image.new("RGB", (540, 1200), self.result)


class SunfishTest(unittest.TestCase):
    def test_random_access_and_live_opening(self):
        stage = Stage()
        before = render(1.91, stage)
        self.assertEqual((before.size, before.mode), ((540, 1200), "RGB"))
        # 深青桌上应有一整尾高亮的鱼，而非几点闪光。
        self.assertGreater(sum(before.getchannel("R").histogram()[210:]), 1000)
        render(6.4, stage)
        start = render(0., stage)
        self.assertEqual(stage.camera, (0., 0., 1.))
        self.assertEqual(start.getpixel((270, 700)), stage.table)
        self.assertEqual(stage.spoons[-1], (417., 910., -55., 0.))
        self.assertEqual(before.tobytes(), render(1.91, stage).tobytes())

    def test_miss_brake_wait_and_loaded_scoop(self):
        def pose(t):
            stage = Stage()
            render(t, stage)
            self.assertEqual(len(stage.spoons), 1)
            return stage.spoons[0]

        hit, stop, wait = pose(2.83), pose(3.2), pose(3.52)
        self.assertLess(hit[0], 270)
        self.assertLess(stop[0], hit[0]-48)
        self.assertGreater(stop[2]-hit[2], 90)
        self.assertLess(abs(stop[0]-wait[0])+abs(stop[1]-wait[1]), 6)
        scoop, load, jump = pose(4.47), pose(4.60), pose(5.65)
        self.assertGreater(scoop[0], wait[0]+110)
        self.assertGreater(load[1], scoop[1]+30)
        self.assertGreater(jump[3], load[3]+120)

    def test_fish_peeks_from_behind_the_foot(self):
        stage = Stage()
        im = render(3.42, stage)
        _, tilt, zoom = stage.camera
        rim = round(700+tilt+385*.325*zoom)
        self.assertEqual(im.crop((0, rim-20, 540, rim)).getcolors(), [(10800, (50, 60, 80))])
        self.assertGreater(max(im.crop((0, rim, 540, rim+50)).getchannel("R").getdata()), 140)

    def test_fish_passes_between_the_tips(self):
        stage = Stage()
        im = render(1.54, stage)
        pan, tilt, zoom = stage.camera

        def sample(y):
            return im.getpixel((round(270+pan+(171-270)*zoom), round(700+tilt+(y-700)*zoom)))

        self.assertEqual(sample(988), stage.table)  # 上筷遮鱼
        self.assertGreater(sample(1006)[0], 150)    # 鱼跨下筷

    def test_change_plate_only_under_the_sun_wave(self):
        a, b = Stage(), Stage((252, 0, 0), (0, 255, 0))
        for t in (194/30, 195/30):
            self.assertEqual(render(t, a).tobytes(), render(t, b).tobytes())
        self.assertEqual(a.results, [0.])
        for t in (7.08, 7.24, 9.49):
            im = render(t, a)
            self.assertAlmostEqual(a.results[-1], t-6.50)
            self.assertEqual(im.crop((40, 150, 500, 920)).getcolors(),
                             [(460*770, a.result)])


if __name__ == "__main__":
    unittest.main()
