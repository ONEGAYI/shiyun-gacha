"""V30.1 聆听契约。取手机合成的中声道，在原始动作声所在的频段测量。"""
import unittest

import numpy as np

from tools.fold import acoustics, nocturne
from tools.lunch.foley import RATE


def energy(pcm, start, end, low=0, high=RATE // 2):
    channel = pcm[round(start*RATE):round(end*RATE)].mean(axis=1) / 32768
    freq = np.fft.rfftfreq(len(channel), 1/RATE)
    power = 2 * np.abs(np.fft.rfft(channel) / len(channel))**2
    return 10 * np.log10(1e-14 + power[(freq >= low) & (freq <= high)].sum())


class MoonlightTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = acoustics.track()
        cls.music = nocturne.music()
        cls.mix = nocturne.mixdown(cls.fx, cls.music)

    def test_scene_is_one_uninterrupted_ten_second_take(self):
        self.assertEqual(self.mix.shape, (480000, 2))
        self.assertEqual(self.mix.dtype, np.dtype('<i2'))
        self.assertLess(np.abs(self.mix.astype(float)).max(), 29000)
        self.assertLess(np.abs(self.mix[[0,-1]]).max(), 2)
        np.testing.assert_array_equal(self.mix.astype('i4')-self.music, self.fx)
        for a,b in ((.02,1.25), (2.0,3.4), (7.12,7.85), (8.35,9.27)):
            self.assertGreater(energy(self.music,a,b), -34, (a,b))

    def test_fold_edges_and_the_two_cracks_stay_in_front(self):
        for t in (2.323, 2.756, 3.523, 4.423, 5.473, 5.604, 7.272):
            args = (t-.005, t+.045, 1000 if t<5 else 1800, 8000)
            fx = energy(self.fx,*args)
            self.assertLess(energy(self.music,*args), fx-10, t)
            self.assertLess(abs(energy(self.mix,*args)-fx), 1.0, t)
        self.assertLess(energy(self.music,4.97,5.86), -60)

    def test_piano_answers_after_the_bowl_and_rebound(self):
        self.assertLess(energy(self.music,7.92,8.24), -30)
        self.assertGreater(energy(self.music,8.33,8.79), -29)
        for t in (139/30,203/30,239/30):
            self.assertLess(energy(self.music,t,t+.08), energy(self.fx,t,t+.08)-9, t)

    def test_refuse_wrong_length_or_a_clipped_mix(self):
        with self.assertRaises(ValueError):
            nocturne.mixdown(self.fx[:-1], self.music)
        with self.assertRaises(ValueError):
            nocturne.mixdown(np.full_like(self.fx, 30000), np.full_like(self.fx, 30000))


if __name__ == '__main__':
    unittest.main()
