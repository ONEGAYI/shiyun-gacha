"""《万灯择一》：用异色测试碗和细格检验收光、推焦和停稳。"""
import unittest
from unittest.mock import Mock

import cv2
import numpy as np

if __package__:
    from . import lights
else:
    import lights


class TenThousandLights(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        table = np.full((1280, 720, 3), (49, 51, 73), np.uint8)
        empty = np.full((460, 640, 4), (255, 0, 255, 0), np.uint8)
        cv2.ellipse(empty, (320, 216), (285, 204), 0, 0, 180, (80, 80, 80, 255), -1)
        cv2.ellipse(empty, (320, 216), (285, 89), 0, 0, 360, (80, 80, 80, 255), -1)
        full = empty.copy()
        full[190:285, 225:415] = (185, 65, 25, 255)
        full[190:285, 225:415:8, 1] = 245
        for plate in (table, empty, full):
            plate.flags.writeable = False
        cls.frame = staticmethod(lights.build(table, empty, full))

    def test_city_moves_and_can_be_sought_out_of_order(self):
        first = self.frame(0)
        self.assertEqual(first.shape, (1280, 720, 3))
        self.assertEqual(first.dtype, np.uint8)
        self.assertGreater(first[:210, :, 0].mean(), first[:210, :, 2].mean())
        self.assertGreater((first[..., 2] > 145).sum(), 6000)
        for t in (1.2, 3.2, 4.8):
            diff = cv2.absdiff(self.frame(t), self.frame(t + .3))
            self.assertGreater(diff.mean(), 3)
        self.frame(7.2)
        np.testing.assert_array_equal(first, self.frame(0))
        np.testing.assert_array_equal(self.frame(np.int64(121) / 30), self.frame(121 / 30))

    def test_warm_light_resolves_on_lip_before_food_sharpens(self):
        y, x = np.ogrid[:1280, :720]
        radius = np.hypot((x - 360) / 283, (y - 756) / 89)
        before = self.frame(6.3)
        rim = before[..., 2][abs(radius - 1) < .12].mean()
        self.assertGreater(rim, before[..., 2][radius < .5].mean() + 50)
        self.assertGreater(rim, before[..., 2][abs(radius - 1.45) < .1].mean() + 50)
        box = np.s_[748:802, 282:438]
        self.assertLess(before[box][..., 1].std(), 10)
        held = self.frame(7.2)[box]
        self.assertGreater(held[..., 1].std(), 48)
        self.assertGreater(held[..., 0].mean(), held[..., 2].mean() + 100)
        self.assertLess(cv2.absdiff(held, self.frame(269 / 30)[box]).mean(), 2)

    def test_final_catchlight_sits_on_front_left_lip_then_goes_out(self):
        lock = self.frame(6.6)
        white = lock.min(axis=2)
        self.assertGreater(white[816:833, 168:198].max(), 245)
        self.assertLess(white[816:833, 522:552].max(), 170)
        self.assertLess(self.frame(7.4)[816:833, 168:198].max(), 110)

    def test_single_porcelain_contact_as_lens_locks(self):
        mix = Mock()
        lights.foley(mix)
        mix.china.assert_called_once()
        self.assertTrue(6.4 <= mix.china.call_args.args[0] <= 6.9)
        for call in mix.air.call_args_list:
            start, duration = call.args[:2]
            self.assertTrue(0 <= start < start + duration <= 9)


if __name__ == "__main__":
    unittest.main()
