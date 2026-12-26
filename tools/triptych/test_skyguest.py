"""V16.1 云上来客：只读这次的新曲，音乐贯穿同一条时间线。"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import wave

import numpy as np

import finish


HERE = Path(__file__).resolve().parent


class Skyguest(unittest.TestCase):
    def test_new_recording_and_action_bed_not_the_morning_score(self):
        import skyguest

        spec = importlib.util.spec_from_file_location(
            "stage_sound", HERE.parents[1] / "tools/art/sound/mix.py")
        desk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(desk)
        seen = set()
        read = desk.read
        music = read("skyguest")

        def recording(name):
            self.assertIn(name, ("skyguest", "foley", "air"))
            seen.add(name)
            return read(name)

        desk.read = recording
        mix = skyguest.master(desk, HERE / "take1.csv")
        self.assertEqual(seen, {"skyguest", "foley", "air"})
        self.assertEqual(mix.shape, (547200, 2))
        self.assertTrue(np.isfinite(mix).all())
        self.assertLess(abs(mix).max(), .84)
        self.assertAlmostEqual(abs(mix).max(axis=1).argmax() / 800, 334, delta=1)
        # 起势、俯冲、自救、送盘和偷窥，与新曲原位置保持一致，没从中间剪掉乐句。
        for first, last in ((8, 133), (148, 254), (364, 435), (446, 561), (589, 660)):
            section = slice(first * 800, last * 800)
            with self.subTest(frame=first):
                self.assertGreater(np.corrcoef(music[section].ravel(), mix[section].ravel())[0, 1], .70)
        self.assertLess(abs(mix[-480:]).max(), .001)

    def test_edition_and_working_track(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            out = folder / "guest.wav"
            subprocess.run([sys.executable, "-B", HERE / "mix.py", "--out", folder,
                            "--skyguest", "--first-wav", out], check=True)
            with wave.open(str(out), "rb") as wav:
                self.assertEqual(wav.getparams()[:4], (2, 2, 48000, 547200))
                master = np.frombuffer(wav.readframes(547200), "<i2")
            takes = finish.select_takes(folder, folder, "1")
            self.assertEqual(takes[0].filename, "V16.1-skyguest.mp4")
            self.assertEqual(takes[1:], finish.TAKES[1:])
            ogg = subprocess.check_output([
                os.environ.get("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin", "-i",
                folder / "t1.ogg", "-f", "f32le", "pipe:1",
            ])
            self.assertGreater(np.corrcoef(master, np.frombuffer(ogg, "<f4"))[0, 1], .98)


if __name__ == "__main__":
    unittest.main()
