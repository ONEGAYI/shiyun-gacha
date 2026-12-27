"""同一碗、同一座桥；测入口、推轨、金叶和交片，不依赖上一帧。"""
import unittest

import porcelain_in as shot
import glaze as g
import numpy as np
from PIL import Image


class Table:
    def base(self, t, **camera):
        return Image.new("RGB", (540, 1200), "#164331")

    def bowl(self, im, x, y, width, **camera):
        pass


class PorcelainEntrance(unittest.TestCase):
    def test_shared_table_and_first_canal_frame(self):
        table = Table()
        self.assertEqual(shot.render(0, table), table.base(0))
        self.assertEqual(shot.render(1/30, table), table.base(1/30))
        for t in (2.5, 74/30):
            im = g.canal(t)
            g.wake(im, t)
            g.petal(im, t)
            self.assertEqual(shot.render(t, table), im)

    def test_foot_is_out_before_870ms_and_seek_is_deterministic(self):
        im = shot.render(26/30, None)
        self.assertEqual((im.size, im.mode), ((540, 1200), "RGB"))
        earlier = shot.render(.75, Table())
        self.assertEqual(im, shot.render(26/30, None))
        rgb = np.asarray(earlier)
        gold = (rgb[:, :, 0] > 234) & (rgb[:, :, 1] > 125) & (rgb[:, :, 2] < 100)
        self.assertGreater(gold[590:790, 180:360].sum(), 100)

    def test_arch_never_stalls_between_landing_and_the_tunnel(self):
        sizes = [g.F*g.R/shot._distance(i/30) for i in range(22, 76)]
        self.assertGreater(min(np.diff(sizes)), .45)
        self.assertAlmostEqual(sizes[-1], g.F*g.R/(1.4+1.16*5.75))

    def test_no_braking_or_reverse_drift_after_entry(self):
        radii = [g.F*g.R/shot._distance(i/30) for i in range(30, 76)]
        self.assertGreater(min(np.diff(radii, 2)), -.01)
        self.assertGreater(radii[30]-radii[0], 60)
        self.assertGreater(shot._leaf(1.)[1]-shot._leaf(1.85)[1], 36)

    def test_leaf_reflects_in_the_glaze_before_touchdown(self):
        panel = Image.new("RGB", (540, 1200))
        shot._reflection(panel, .60, shot._leaf(.60))
        self.assertGreater((np.asarray(panel)[707:820, :, 0] > 102).sum(), 120)

    def test_boat_sails_near_the_axis_and_flows_into_the_next_shot(self):
        for i in range(26, 72):
            x, y, width, angle, roll = shot._leaf(i/30)
            self.assertLess(abs(x-270), 64)
            self.assertGreater(width*roll, 23)
        np.testing.assert_allclose(shot._leaf(2.5), g.flight(2.5))


if __name__ == "__main__":
    unittest.main()
