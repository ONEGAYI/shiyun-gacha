"""按家庭包的命令实际编码、解码，逐声道对照定稿换轨用的 PCM。"""
from io import BytesIO
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave

import numpy as np


ROOT = Path(__file__).resolve().parents[1]


class MealAudioTest(unittest.TestCase):
    def check_export(self, command, meal, samples, music, effects):
        build = ROOT / 'build'
        build.mkdir(exist_ok=True)
        expected = {'music': music, 'effects': effects, 'mix': music.astype('i4') + effects}
        with TemporaryDirectory(dir=build) as tmp:
            out = Path(tmp) / '手机 分轨' / meal
            subprocess.run([sys.executable, '-B', *command, out], cwd=ROOT, check=True)
            self.assertEqual({p.name for p in out.iterdir()}, {k+'.ogg' for k in expected})
            for name, reference in expected.items():
                with self.subTest(meal=meal, track=name):
                    path = out / (name+'.ogg')
                    with path.open('rb') as ogg:
                        self.assertEqual(ogg.read(4), b'OggS')
                        self.assertIn(b'\x01vorbis', ogg.read(64))
                    pcm = subprocess.check_output([
                        os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error', '-nostdin',
                        '-i', path, '-c:a', 'pcm_s16le', '-f', 'wav', 'pipe:1'])
                    with wave.open(BytesIO(pcm)) as wav:
                        self.assertEqual(wav.getparams()[:3], (2, 2, 48000))
                        decoded = np.frombuffer(wav.readframes(samples + 1), '<i2').reshape(-1, 2)
                    self.assertEqual(decoded.shape, (samples, 2))
                    # 保持原时基和电平逐声道比较，单看相关性无法发现重复叠加。
                    signal = reference.astype(float)
                    error = np.mean((decoded - signal)**2, axis=0)
                    self.assertTrue(np.all(error < .01 * np.mean(signal**2, axis=0)), error)

    def test_fold_30_4(self):
        from tools.fold import legato
        self.check_export(['-m', 'tools.fold.mobile_audio'], 'fold', 480000, *legato.stems())

    def test_noon_22_3(self):
        from tools.lunch.river import field
        self.check_export(['tools/lunch/river/mobile.py', 'sound'], 'noon', 460800, *field.stems())

    def test_sparrow_26_7(self):
        with patch.object(sys, 'path', [str(ROOT / 'tools/gust'), *sys.path]):
            import dawn
            version, effects = dawn.select_effects(recorded=True)
            self.assertEqual(version, 'V26.7')
            self.check_export(['tools/gust/mobile.py', '--sound-only'], 'sparrow', 480000,
                              dawn.music(), effects)
