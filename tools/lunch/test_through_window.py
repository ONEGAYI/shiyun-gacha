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
        stage.lunch_table.return_value = table.copy()
        last = shot.render(6., stage)
        stage.lunch_table.assert_called_once_with(6.)
        g.draw_petal(table, 346, 733, 54, -16, .78, shadow=.3)
        self.assertTrue(last.tobytes() == table.tobytes())
        for pos, end in zip(shot.flight(6 - 1/30)[:2], (346, 733)):
            self.assertAlmostEqual((end-pos)*30, 320, delta=50)

    def test_pavilion_only_beyond_the_canal_then_no_further_occlusion(self):
        import through_window as shot
        import numpy as np
        from studio import Studio
        from PIL import Image

        stage = Studio()
        stage.lunch_table = Mock(side_effect=lambda t: Image.new("RGB", (540, 1200), "#bc4cc7"))
        early = np.asarray(shot.render(125/30, stage))
        stage.lunch_table.assert_not_called()
        # 原来出现整条墙背的位置应仍有流动的绿水。
        self.assertGreater(early[780:1000, :15, 1].std(), 6)
        visible = np.asarray(shot.render(4.9, stage))
        self.assertTrue(np.all(visible[675:716, 294:350] == [188, 76, 199]))
        stage.lunch_table.assert_called_once_with(4.9)
        sill = np.asarray(shot.render(5.34, stage))
        self.assertGreater(np.count_nonzero(sill[1070:,:,1] != 76), 1400)
        # 越过窗台以后，再近的檐背也不能穿回镜头前方。
        before = np.asarray(shot.render(5.54, stage))
        self.assertTrue(np.all(before[:350] == [188, 76, 199]))
        released = np.asarray(shot.render(5.58, stage))
        self.assertTrue(np.all(released[:518] == [188, 76, 199]))
        self.assertTrue(np.all(released[760:] == [188, 76, 199]))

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
