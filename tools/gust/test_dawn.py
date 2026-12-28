"""V26.5 配乐须在抓沿后接戏，给两啄和拂帘让位。"""
import unittest

import numpy as np

import cues
import dawn


def level(track, start, end):
    mono = track[round(start*cues.RATE):round(end*cues.RATE)].mean(axis=1)
    return 10*np.log10(1e-14 + np.mean((mono / 32768.)**2))


class MorningTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fx = (cues.sound() * 32767).astype('<i2')
        cls.score = dawn.music()
        cls.mix = dawn.mixdown(cls.fx, cls.score)

    def test_original_effects_survive_the_full_take(self):
        self.assertEqual(self.mix.shape, (480000, 2))
        self.assertEqual(self.mix.dtype, np.dtype('<i2'))
        np.testing.assert_array_equal(self.mix.astype('i4')-self.score, self.fx)
        self.assertLess(np.abs(self.mix.astype('i4')).max(), 29000)
        self.assertLessEqual(np.abs(self.mix[[0,-1]]).max(), 2)

    def test_pecks_slip_catch_and_curtain_stay_in_front(self):
        for t in (52/30, 62/30, 76/30, 2.77, 93/30, 4.36):
            window = (t-.012, t+.05)
            self.assertLess(level(self.score, *window), level(self.fx, *window)-12, t)
        for start in (6.12, 6.57, 6.92, 7.2):
            window = (start, start+.18)
            self.assertLess(level(self.score, *window), level(self.fx, *window)-14, start)

    def test_audible_question_rescue_and_sustained_warm_answer(self):
        for span in ((.3,1.3), (3.2,3.75), (3.75,4.2), (4.8,5.3),
                     (7.6,8.1), (8.1,8.6), (8.6,9.15)):
            self.assertGreater(level(self.score, *span), -30, span)
        self.assertLess(level(self.score, 9.8,10), -55)

    def test_refuse_short_or_clipped_audio(self):
        with self.assertRaises(ValueError):
            dawn.mixdown(self.fx[:-1], self.score)
        loud = np.full_like(self.fx, 29000)
        with self.assertRaises(ValueError):
            dawn.mixdown(loud, loud)


if __name__ == '__main__':
    unittest.main()
