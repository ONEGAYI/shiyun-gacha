"""V30.4《折夜成席》：月印处音乐不断，声效与琴句仍在原位。"""
import unittest

import numpy as np

from tools.fold import field, legato, nocturne
from tools.fold.test_nocturne import energy
from tools.lunch.foley import RATE


class LegatoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original, cls.original_fx = field.stems()
        cls.music, cls.fx = legato.stems()
        cls.mix = nocturne.mixdown(cls.fx, cls.music)

    def test_preserve_effects_and_the_original_piano_answer(self):
        np.testing.assert_array_equal(self.fx, self.original_fx)
        self.assertEqual(self.music.shape, (10*RATE, 2))
        self.assertEqual(self.music.dtype, np.dtype('<i2'))
        np.testing.assert_array_equal(self.music[:round(3.6*RATE)], self.original[:round(3.6*RATE)])
        np.testing.assert_array_equal(self.music[7*RATE:], self.original[7*RATE:])

    def test_audible_bow_through_the_seal_and_the_former_pause(self):
        # 只量配乐的弓弦音区。不能靠水声、碎裂声或混响底噪冒充续音。
        self.assertGreater(energy(self.music, 5.66, 5.76, 155, 850), -41)
        for step in range(76, 135):
            a = step/20
            bow = energy(self.music, a, a+.10, 155, 850)
            self.assertGreater(bow, -45, a)
            self.assertLess(bow, -30, a)

    def test_two_cracks_star_and_impacts_stay_in_front(self):
        for t in (5.473, 5.604, 7.272):
            window = (t-.005,t+.045,1800,8000)
            hit = energy(self.fx,*window)
            self.assertGreater(hit-energy(self.music,*window), 10, t)
            self.assertLess(abs(energy(self.mix,*window)-hit), 1, t)
        for t in (139/30,203/30,239/30):
            self.assertGreater(energy(self.fx,t,t+.08)-energy(self.music,t,t+.08), 9, t)
