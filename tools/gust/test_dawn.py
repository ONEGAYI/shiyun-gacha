"""V26.5 配乐须在抓沿后接戏，给两啄和拂帘让位。"""
import unittest
from unittest.mock import patch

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


class CurtainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = (cues.sound() * 32767).astype('<i2')
        cls.after = (cues.sound(linen=True) * 32767).astype('<i2')

    def test_keep_pecks_rescue_and_music_at_their_original_level(self):
        end = round(5.34*cues.RATE)
        np.testing.assert_array_equal(self.before[:end], self.after[:end])
        score = dawn.music()
        mix = dawn.mixdown(self.after, score)
        np.testing.assert_array_equal(mix.astype('i4') - self.after, score)

    def test_no_sustained_spray_over_the_window_or_inside(self):
        def hiss(track, start, end):
            x = track[round(start*cues.RATE):round(end*cues.RATE)].mean(axis=1)
            hz = np.fft.rfftfreq(len(x), 1/cues.RATE)
            band = np.fft.rfft(x)[(hz >= 1500) & (hz <= 7000)]
            return 10*np.log10(np.sum(abs(band)**2))
        for a, b in ((5.80,6.02), (6.20,6.55), (6.57,7.38), (8.3,9.5)):
            self.assertLess(hiss(self.after,a,b), hiss(self.before,a,b)-10, (a,b))

    def test_two_quiet_grips_then_one_pass_in_the_foreground(self):
        first, second = [level(self.after, f/30-.008, f/30+.024) for f in (181,184)]
        self.assertGreater(first, second+1)
        self.assertGreater(second, level(self.after,6.2,6.36)+2)
        # 纱帘遮满画面 F201–213。最响的一瞬在这里，前后要能听出留白。
        cloth = level(self.after,6.7,7.1)
        self.assertGreater(cloth, -35)
        for span in ((6.26,6.50), (7.23,7.43)):
            self.assertGreater(cloth, level(self.after,*span)+8, span)


class FieldRecordingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 新版不能再通过旧母带、噪声发生器或旧视频里的音轨来补缺。
        with patch.object(cues, 'sound', side_effect=AssertionError('用了旧拟音')), \
             patch('numpy.random.default_rng', side_effect=AssertionError('生成了噪声')):
            cls.version, cls.fx = dawn.select_effects(recorded=True)

    def test_synchronized_recordings_without_an_extra_music_pass(self):
        self.assertEqual(self.version, 'V26.7')
        self.assertEqual(self.fx.dtype, np.dtype('<i2'))
        self.assertEqual(self.fx.shape, (480000, 2))
        score = dawn.music()
        full = dawn.mixdown(self.fx, score)
        np.testing.assert_array_equal(full.astype('i4')-self.fx, score)
        self.assertLessEqual(abs(full[[0,-1]]).max(), 2)
        self.assertLess(level(self.fx,7.6,9.6), -43)

    def test_contact_peaks_within_half_a_frame(self):
        for f in (24,52,62,76,83,93,181,184,206):
            at = f*1600
            local = abs(self.fx[at-1600:at+1600].astype(float)).max(axis=1)
            self.assertLess(abs(local.argmax()-1600), 800, f)
            self.assertGreater(local.max(), 1800, f)

    def test_audible_wings_and_window_but_no_noise_wall(self):
        for span in ((.22,.70), (3.20,3.60), (3.87,4.17), (5.05,5.67)):
            self.assertGreater(level(self.fx,*span), -38, span)
        for span in ((5.80,6.01), (6.20,6.5), (7.25,7.60)):
            self.assertLess(level(self.fx,*span), -37, span)
        self.assertGreater(level(self.fx,6.7,7.10), -35)

    def test_no_fallback_if_a_field_recording_is_missing(self):
        with patch('wave.open', side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                dawn.select_effects(recorded=True)
        with self.assertRaises(ValueError):
            dawn.select_effects(linen=True, recorded=True)


if __name__ == '__main__':
    unittest.main()
