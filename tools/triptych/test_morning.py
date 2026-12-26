"""针对《第一筷，给你》的听感回归：不断气、拍玻璃只一次、递盘取代五星连击。"""
import csv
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
FFMPEG = os.environ.get("FFMPEG","ffmpeg")
RATE = 48000


def decode(path):
    data = subprocess.check_output([FFMPEG, "-v","error","-nostdin","-i",path,
                                    "-f","f32le","pipe:1"])
    return np.frombuffer(data, "<f4").reshape(-1,2)


def rms(x):
    return np.sqrt(np.mean(np.square(x)))


class Morning(unittest.TestCase):
    def test_full_phrasing_on_screen_and_on_phone(self):
        with (HERE/"take1.csv").open() as f:
            cue = {r["beat"]:int(r["frame"])*800 for r in csv.DictReader(f)}
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            master = root / "morning.wav"
            subprocess.run([sys.executable,"-B",HERE/"mix.py","--out",root,
                            "--morning","--first-wav",master],check=True)
            with wave.open(str(master)) as f:
                self.assertEqual(f.getparams()[:4],(2,2,RATE,547200))
            x = decode(master)
            phone = decode(root/"t1.ogg")
            self.assertEqual(x.shape,phone.shape)
            self.assertGreater(np.corrcoef(x.ravel(),phone.ravel())[0,1],.98)
            self.assertFalse(any(root.glob("*.apk")))
            self.assertLess(abs(x).max(),.9)
            # 让音量可以退后，但不要让风和音乐被剪出真空。取中部连续100ms窗。
            bars = np.sqrt(np.mean(np.square(x.reshape(-1,4800,2)),axis=(1,2)))
            self.assertGreater(bars[2:-4].min(),.001)
            # 俯冲刹住时，笛音的尾气要交给风，不要几格内掉进空场。
            with self.subTest(transition="俯冲到桌边"):
                before = x[cue["brake"] - 18000 : cue["brake"] - 12000]
                after = x[cue["tuck"] : cue["tuck"] + 6400]
                self.assertGreater(rms(after), rms(before) * .25)
            self.assertLess(rms(x[-1200:]),.0003)
            glass = cue["glass"]
            self.assertLess(abs(int(np.argmax(abs(x).max(axis=1)))-glass),800)
            self.assertGreater(rms(x[glass:glass+1200]),rms(x[glass-6000:glass-3000])*2)
            # 失手不是静音重开；保留滑动内两次轻微阻力。
            self.assertGreater(rms(x[cue["pull"]:cue["hook"]]),.002)
            self.assertGreater(rms(x[cue["stars"]:cue["title"]]),.018)
            # 开始、撞上、递到面前都应听得到；手机合成单声道不能大幅抵消。
            self.assertGreater(rms(x.mean(axis=1)),.7*rms(x))
            # 两种配音各自保留；未换声的另外两个方向仍用原混音。
            other=root/"original"
            subprocess.run([sys.executable,"-B",HERE/"mix.py","--out",other],check=True)
            for i in (2,3):
                name=f"t{i}.ogg"
                np.testing.assert_array_equal(decode(other/name),decode(root/name))
            # 新混音与旧混音共用手机文件名，但不能在片库里彼此冒充。
            for folder, filename in ((root, "V16.1-morning.mp4"), (other, "V16.1-for-you.mp4")):
                takes = finish.select_takes(folder, root, "1")
                self.assertEqual(takes[0].filename, filename)
                self.assertEqual(takes[1:], finish.TAKES[1:])
            old=decode(other/"t1.ogg")
            old_bars = np.sqrt(np.mean(np.square(old.reshape(-1,4800,2)),axis=(1,2)))
            self.assertLess(old_bars[2:-4].min(),.0001)
            self.assertLess(np.count_nonzero(bars<.001),np.count_nonzero(old_bars<.001)/2)


if __name__=="__main__":
    unittest.main()
