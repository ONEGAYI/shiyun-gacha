"""家庭版的声音开关要选同一乐句或同一组拟音，不能把二者一起静音。"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from morning import effects

HERE = Path(__file__).resolve().parent


def pcm(path):
    raw = subprocess.check_output([
        os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error', '-nostdin', '-i', path,
        '-ar', '48000', '-ac', '2', '-f', 'f32le', 'pipe:1',
    ])
    return np.frombuffer(raw, '<f4')


class SwitchesTest(unittest.TestCase):
    def test_stems_follow_the_same_clock_without_changing_the_default(self):
        spec = importlib.util.spec_from_file_location('stage', HERE.parents[1] / 'tools/art/sound/mix.py')
        desk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(desk)
        music = desk.read('skyguest').ravel()
        foley = effects(desk, HERE / 'take1.csv').ravel()
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            command = [sys.executable, '-B', HERE / 'mix.py', '--skyguest', '--first-only']
            subprocess.run([*command, '--out', folder / 'plain'], check=True)
            subprocess.run([*command, '--switches', '--out', folder], check=True)
            self.assertEqual((folder / 'plain/t1.ogg').read_bytes(), (folder / 't1.ogg').read_bytes())
            for key, source, other in [('music', music, foley), ('effects', foley, music)]:
                decoded = pcm(folder / (key + '.ogg'))
                self.assertEqual(len(decoded), 547200 * 2)
                self.assertGreater(np.corrcoef(decoded, source)[0, 1], .93)
                self.assertLess(abs(np.corrcoef(decoded, other)[0, 1]), .08)
                self.assertLess(np.max(abs(decoded)), .94)
