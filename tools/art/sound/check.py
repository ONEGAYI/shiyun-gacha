"""检查手机实际播放的 Vorbis 解码结果；可传入待审的 Ogg 路径。"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np


TRACK = Path("app/build/generated/shiyun/res/raw/plunge.ogg")


def rms(x):
    return 10 * np.log10(max(1e-16, np.mean(x ** 2)))


class Soundtrack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = TRACK.read_bytes()
        assert data.startswith(b"OggS")
        offset = data.index(b"\x01vorbis") + 7
        version, channels, rate = struct.unpack_from("<IBI", data, offset)
        assert (version, channels, rate) == (0, 2, 48000)
        pcm = subprocess.check_output([
            os.environ.get("FFMPEG", "ffmpeg"), "-nostdin", "-v", "error",
            "-i", str(TRACK), "-f", "f32le", "pipe:1",
        ])
        cls.audio = np.frombuffer(pcm, "<f4").reshape(-1, 2)

    def part(self, a, b):
        return self.audio[round(48000 * a):round(48000 * b)]

    def test_clock_and_headroom(self):
        self.assertEqual(self.audio.shape, (561 * 800, 2))
        self.assertLess(np.max(abs(self.audio)), .92)
        self.assertLess(rms(self.audio[-2400:]), -60)
        self.assertGreater(rms(self.part(8, 8.4)), -46)

    def test_no_dropout_behind_lid(self):
        # 竹盖盖住的是音色，不是静音键；包括两次摩擦之间的空隙。
        for t in range(49, 62):
            with self.subTest(t=t / 10):
                self.assertGreater(rms(self.part(t / 10, (t + 1) / 10)), -41)

    def test_release(self):
        def treble(a, b):
            x = self.part(a, b)
            bins = np.fft.rfft(x * np.hanning(len(x))[:, None], axis=0)
            return rms(abs(bins[round(1200 * (b - a)):]))

        self.assertGreater(treble(6.24, 6.59) - treble(5.86, 6.21), 5)

    def test_contacts_and_five_seals(self):
        # 看片头提交时钟，不给编码器的延迟另加偏移。高频起音要在触点后两帧内。
        for frame in (240, 288, 402, 426, 432, 438, 444, 450):
            t = frame / 60
            with self.subTest(frame=frame):
                attack = rms(np.diff(self.part(t, t + 2 / 60), axis=0))
                before = rms(np.diff(self.part(t - .05, t - 1 / 60), axis=0))
                self.assertGreater(attack - before, 3)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        TRACK = Path(sys.argv.pop(1))
    unittest.main()
