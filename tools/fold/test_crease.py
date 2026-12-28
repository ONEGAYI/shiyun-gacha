"""《折夜成席》V30.2：纸翼可换，水、蜡、桌、瓷仍取原来的声音。"""
import unittest

import numpy as np

from tools.fold import acoustics, crease, nocturne
from tools.fold.test_nocturne import energy


class PaperStemTest(unittest.TestCase):
    def test_loud_paper_cannot_wrap_before_the_room_mix(self):
        def overload(mix):
            mix.put(203/30, np.ones(48), 0)

        with self.assertRaises(ValueError):
            acoustics.track(paper=overload)

    def test_removing_the_old_pages_keeps_the_rest_sample_exact(self):
        original = acoustics.track()
        dry = acoustics.track(paper=lambda mix: None)
        # 旧纸的混响也应消失；离开这些尾音，不能改变增益或随机底声。
        for a, b in ((0, 40), (144, 171), (236, 300)):
            np.testing.assert_array_equal(dry[a*1600:b*1600], original[a*1600:b*1600])
        for a, b in ((2.1, 2.35), (2.55, 2.8), (3.3, 3.56), (4.2, 4.48),
                     (6.32, 6.68), (6.93, 7.16)):
            self.assertLess(energy(dry, a, b, 2600, 8500),
                            energy(original, a, b, 2600, 8500) - 6, a)


class CreaseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = crease.effects()
        cls.dry = acoustics.track(paper=lambda mix: None)
        cls.pages = cls.fx.astype('i4') - cls.dry

    def test_water_cracks_star_and_china_stay_at_original_gain(self):
        self.assertEqual(self.fx.shape, (480000, 2))
        self.assertEqual(self.fx.dtype, np.dtype('<i2'))
        for a, b in ((0, 62), (144, 171), (213, 300)):
            np.testing.assert_array_equal(self.fx[a*1600:b*1600], self.dry[a*1600:b*1600])
        score = nocturne.music()
        full = nocturne.mixdown(self.fx, score)
        np.testing.assert_array_equal(full.astype('i4')-self.fx, score)

    def test_folds_land_on_the_four_frames_with_a_light_reply(self):
        peaks = []
        for f in (72, 85, 108, 135):
            # 不再像旧版的擦声那样每次提前 77 ms；贴合前能听见纸弯起来。
            t = f/30
            contact = np.abs(self.pages[f*1600-9600:f*1600+4800]).max(axis=1)
            self.assertLess(abs(contact.argmax()-9600), 480, f)
            peaks.append(contact.max())
            self.assertGreater(energy(self.pages, t-.14, t-.025, 170, 1600), -49, f)
            body = energy(self.pages, t-.16, t+.06, 170, 1800)
            self.assertLess(energy(self.pages, t-.16, t+.06, 3000, 9500), body-8, f)
        left, right, near, far = peaks
        self.assertGreater(near, left)
        self.assertGreater(left, right)
        self.assertGreater(near, 1.4*far)
        self.assertGreater(min(peaks), 4200)

    def test_wings_open_into_one_slap_then_leave_the_star_alone(self):
        for start, end, floor in ((174, 182, -46), (183, 193, -41), (196, 203, -36)):
            a, b = start/30, end/30
            body = energy(self.pages, a, b, 140, 1600)
            self.assertGreater(body, floor, start)
            self.assertLess(energy(self.pages, a, b, 3000, 9500), body-10, start)
        # 只在桌身抵桌的同一帧贴实，不能跟着星尖再刮一遍。
        drop = np.abs(self.pages[189*1600:211*1600]).max(axis=1)
        self.assertLess(abs(drop.argmax()-14*1600), 800)


if __name__ == '__main__':
    unittest.main()
