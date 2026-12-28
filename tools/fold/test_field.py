"""V30.3 实录动作与保留的月印、金箔属于不同声部。"""
import unittest
from unittest.mock import patch

import numpy as np

from tools.fold import acoustics, field, nocturne


class PaperRecordings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(acoustics,'track',side_effect=AssertionError('用了旧纸轨')), \
             patch('numpy.random.default_rng',side_effect=AssertionError('实物不应铺噪声')):
            cls.real = field.physical()
        cls.seal = field.moon()
        cls.music, cls.fx = field.stems()

    def test_original_music_and_complete_ten_seconds(self):
        np.testing.assert_array_equal(self.music, nocturne.music())
        self.assertEqual(self.fx.shape, (480000,2))
        self.assertEqual(self.fx.dtype, np.dtype('<i2'))
        self.assertLess(abs(nocturne.mixdown(self.fx,self.music).astype(float)).max(),29000)

    def test_four_creases_close_and_open_then_the_bowl_lands(self):
        peaks = []
        for frame in (72,85,108,135,139,203,239):
            center = frame*1600
            section = abs(self.fx[center-1280:center+1280].astype(float)).max(1)
            self.assertLess(abs(section.argmax()-1280), 800, frame)
            self.assertGreater(section.max(), 4200, frame)
            peaks.append(section.max())
        self.assertGreater(peaks[2],peaks[1])
        self.assertGreater(peaks[2],peaks[3])
        self.assertLess(np.std(self.fx[round(8.55*48000):]), 150)

    def test_only_the_moon_sequence_uses_designed_sound(self):
        self.assertEqual(np.count_nonzero(self.seal[:round(5.24*48000)]),0)
        self.assertEqual(np.count_nonzero(self.seal[round(7.46*48000):]),0)
        for frame in (164,168,218):
            center = frame*1600
            part = slice(center-120,center+1600)
            self.assertGreater(abs(self.seal[part]).max(), .024, frame)
            self.assertLess(abs(self.real[part]).max(), .025, frame)
        self.assertLess(np.std(self.fx[round(4.98*48000):round(5.23*48000)]),150)
