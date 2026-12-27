"""样片的时长、纯拟音同步与缺帧拒绝。"""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from motion import PECK, COUNT, FPS
import finish


class Reel(unittest.TestCase):
    def test_impacts(self):
        a=finish.foley()
        self.assertEqual(a.shape,(COUNT*48000//FPS,2))
        self.assertLessEqual(abs(a).max(),.85)
        for t in (*PECK,2.86,3.54,6.11):
            self.assertGreater(abs(a[int((t-.05)*48000):int((t+.05)*48000)]).max(),.07)

    def test_no_truncation(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                finish.check_frames(Path(d))
