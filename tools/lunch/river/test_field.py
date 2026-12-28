"""V22.3 的配乐、动作触点和实录来源。"""
import unittest
from unittest.mock import patch

import numpy as np

from tools.lunch.river import field


class RiverRecordings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(field.compose, 'track', side_effect=AssertionError('复用了旧拟音')), \
             patch('numpy.random.default_rng', side_effect=AssertionError('不应生成环境噪声')):
            cls.music, cls.fx = field.stems()

    def test_keep_the_approved_score_without_retiming_or_ducking(self):
        old = field.compose.soundtrack(field.compose.track('A'))['music']
        expected = (old*32767).round().astype('<i2')
        np.testing.assert_array_equal(self.music, expected)
        self.assertEqual(self.fx.shape, (460800,2))
        self.assertLess(abs(self.fx.astype('i4')+self.music).max(), 29500)

    def test_spoon_water_tray_and_lettering_take_turns(self):
        for t in (.75, 4.69, 6.85, 7.55):
            strike = abs(self.fx[round(48000*t)-960:round(48000*t)+960].astype(float))
            self.assertLess(abs(strike.max(1).argmax()-960), 400, t)
            self.assertGreater(strike.max(), 5400, t)
        for a,b in ((1.5,2.5), (3.6,4.25), (4.26,4.55)):
            section = self.fx[round(a*48000):round(b*48000)].mean(1)
            self.assertGreater(np.std(section), 270, a)
        self.assertLess(np.std(self.fx[8*48000:]), 180)

    def test_missing_source_is_not_replaced_with_noise(self):
        with patch('wave.open', side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):
                field.stems()
