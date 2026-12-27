"""滑釉归桌：首尾同帧交接，桌边仍有右下的惯性。"""
import unittest

import numpy as np

import return_glaze as shot
import glaze as g
from studio import Studio


class ReturnGlaze(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.studio = Studio()

    def test_handoffs_in_reverse_order(self):
        last = self.studio.base(6., pan=0, tilt=-122, zoom=1.2,
                                bowl=False, spoon=False, props=False)
        g.draw_petal(last, 346, 733, 54, -16, .78, shadow=.3)
        self.assertEqual(last, shot.render(6., self.studio))

        first = g.canal(4.)
        g.wake(first, 4.)
        g.petal(first, 4.)
        self.assertEqual(first, shot.render(4., self.studio))

    def test_skiff_stays_low_and_keeps_moving_at_handoff(self):
        path = np.array([shot.flight(i/30) for i in range(120, 181)])
        x, y, size, _, roll = path.T
        self.assertTrue(np.all((x > size) & (x < 540-size)))
        self.assertTrue(np.all((y > 590) & (y < 800)))
        self.assertGreater(np.min(size * roll), 26)
        self.assertLess(np.hypot(np.diff(x), np.diff(y)).max(), 23)
        np.testing.assert_allclose((path[-1, :2]-path[-2, :2])*30, [320, 320], atol=43)

    def test_seek_on_curved_wall_leaves_no_state(self):
        bent = shot.render(4.87, self.studio)
        clear = shot.render(5.95, self.studio)
        self.assertEqual((bent.size, bent.mode), ((540, 1200), "RGB"))
        self.assertEqual(bent, shot.render(4.87, self.studio))
        # 碗腹的亮瓷和蓝墨在左侧；离开旧碗后，这里只剩深色漆桌。
        patch = (28, 596, 193, 685)
        light = lambda frame: np.mean(np.asarray(frame.crop(patch).convert('L')))
        self.assertGreater(light(bent), light(clear)+25)


if __name__ == '__main__':
    unittest.main()
