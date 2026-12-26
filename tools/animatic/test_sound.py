"""检查《偷看一眼》实际解码落点。用法：python -B tools/animatic/test_sound.py <成片.ogg>"""
import os
from pathlib import Path
import struct
import subprocess
import sys
import unittest

import numpy as np


TRACK = Path(__file__).resolve().parents[2] / "app/build/generated/animatic/res/raw/board_mix.ogg"


def db(x):
    return 10 * np.log10(max(1e-16, np.mean(x ** 2)))


class AnimaticSound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = TRACK.read_bytes()
        assert data.startswith(b"OggS")
        offset = data.index(b"\x01vorbis") + 7
        assert struct.unpack_from("<IBI", data, offset) == (0, 2, 48000)
        pcm = subprocess.check_output([
            os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin",
            "-i", str(TRACK), "-f", "f32le", "pipe:1",
        ])
        cls.audio = np.frombuffer(pcm, "<f4").reshape(-1, 2)

    def part(self, a, b):
        return self.audio[a * 800:b * 800]

    def edge(self, a, b):
        return db(np.diff(self.part(a, b), axis=0))

    def test_clock_and_headroom(self):
        self.assertEqual(self.audio.shape, (540 * 800, 2))
        self.assertLess(np.max(abs(self.audio)), .92)
        self.assertLess(db(self.audio[-2400:]), -60)

    def test_impacts(self):
        # 提梁、撞镜、落盘、五星：以各自画面触点为零，不补播放器延迟。
        for f in (231, 273, 377, 404, 410, 416, 422, 428):
            with self.subTest(frame=f):
                self.assertGreater(self.edge(f, f + 2) - self.edge(f - 3, f - 1), 3)

    def test_glass(self):
        # 静滞要闷，失手要打开。两次湿擦之间不能断音。
        self.assertGreater(self.edge(350, 366) - self.edge(279, 289), 6)
        for f in range(278, 344, 6):
            with self.subTest(frame=f):
                self.assertGreater(db(self.part(f, f + 6)), -42)

    def test_attempts(self):
        # 左下回钩、右下急扣，核对两处刹停瞬态与方向。
        for f, side in ((299, 0), (317, 1)):
            with self.subTest(frame=f):
                x = np.diff(self.part(f - 2, f + 2), axis=0)
                self.assertGreater(db(x) - self.edge(f + 3, f + 7), 4)
                self.assertGreater(db(x[:, side]) - db(x[:, 1 - side]), 1)
                # 不只确认高频刮擦：底乐不能把回钩后撑住的短顿填满。
                stop = db(self.part(f + 3, f + 7))
                self.assertGreater(db(self.part(f - 2, f + 2)) - stop, 3)

    def test_peek(self):
        # 落款余音退远，右下探头，犹豫，急退。尾声不能再抢一次主角。
        quiet = db(self.part(474, 482))
        self.assertLess(quiet, db(self.part(434, 444)) - 16)
        for f in (488, 510):
            with self.subTest(frame=f):
                x = self.part(f - 1, f + 3)
                self.assertGreater(db(x), quiet + 6)
                self.assertLess(db(x), db(self.part(273, 277)) - 10)
                self.assertGreater(db(x[:, 1]), db(x[:, 0]) + 1)
        self.assertLess(db(self.part(494, 499)), db(self.part(487, 491)) - 6)


if __name__ == "__main__":
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        TRACK = Path(sys.argv.pop(1))
    unittest.main()
