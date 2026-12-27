"""借桥穿窗的交片点、色界和运动连续性。"""
import unittest
from unittest.mock import Mock


class WindowShot(unittest.TestCase):
    def test_joins_blue_bridge(self):
        import through_window as shot
        import glaze as g

        expected = g.canal(3.1)
        g.wake(expected, 3.1)
        g.petal(expected, 3.1)
        self.assertTrue(shot.render(3.1, None).tobytes() == expected.tobytes())

    def test_leaves_table_in_motion_with_no_plate(self):
        import through_window as shot
        import glaze as g
        from PIL import Image

        table = Image.new("RGB", (540, 1200), "#346464")
        stage = Mock()
        stage.base.return_value = table.copy()
        last = shot.render(6., stage)
        stage.base.assert_called_once_with(6., pan=0., tilt=-122., zoom=1.2,
                                           bowl=False, spoon=False, props=False)
        g.draw_petal(table, 346, 733, 54, -16, .78, shadow=.3)
        self.assertTrue(last.tobytes() == table.tobytes())
        for pos, end in zip(shot.flight(6 - 1/30)[:2], (346, 733)):
            self.assertAlmostEqual((end-pos)*30, 320, delta=50)

    def test_far_bank_visible_before_leaving_the_shadow(self):
        import through_window as shot
        import numpy as np

        # 空白替身只替换远岸，桥石仍应处在青花暗部。
        stage = Mock()
        stage.bg = np.full((1010, 1010, 3), [61, 186, 56], dtype=np.uint8)
        frame = np.asarray(shot.render(3.83, stage), dtype=int)
        r, green, b = frame[0:120].mean(axis=(0, 1))
        self.assertGreater(b, green)
        self.assertLess(green, 100)
        r, green, b = frame[432:552, 220:310].mean(axis=(0, 1))
        self.assertGreater(green, b + 50)

    def test_passes_lattice_without_losing_leaf(self):
        import through_window as shot
        import numpy as np

        from studio import Studio
        stage = Studio()
        start = shot.render(4.67, stage)
        self.assertEqual((start.mode, start.size), ("RGB", (540, 1200)))
        for t in (5.63, 4.45, 4.92, 5.28, 4.67):
            frame = shot.render(t, stage)
            x, y = map(round, shot.flight(t)[:2])
            patch = np.asarray(frame)[y-35:y+35, x-35:x+35]
            r, green, b = patch.transpose(2, 0, 1)
            self.assertGreater(((r > 235) & (green > 110) & (b < 96)).sum(), 150)
        self.assertTrue(start.tobytes() == frame.tobytes())


if __name__ == "__main__":
    unittest.main()
