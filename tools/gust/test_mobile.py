"""早雀手机空景、摄影表与纯拟音；不烘焙整段动画。"""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

import cues
import mobile
import painted


class MobileTest(unittest.TestCase):
    def output(self):
        build = Path(__file__).resolve().parents[2] / 'build/atlas'
        build.mkdir(parents=True, exist_ok=True)
        tmp = TemporaryDirectory(dir=build)
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name) / '早雀 取景'

    def test_repository_paintings_and_empty_set(self):
        root = Path(__file__).resolve().parents[2] / 'art/gust'
        art, room = painted.read_art(root)
        self.assertEqual([a.shape for a in (*art, room)], [(1672, 941, 3)] * 5)
        empty, back = painted.read_art(root, with_plate=False)
        self.assertIsNone(empty[3])
        for a, b in zip((*art[:3], room), (*empty[:3], back)):
            np.testing.assert_array_equal(a, b)

    def test_empty_table_keeps_only_light_and_moving_bird(self):
        # 匀色桌面能暴露任何残留的盘影、餐品和热气。揭帘初期雀影尚未入画。
        draw = painted.kitchen_layer(None, np.full((1672, 941, 3), 128, np.uint8))
        self.assertTrue((draw(224/30) == 128).all())
        nod = draw(279/30)
        self.assertGreater(nod[1170:1190, 260:280].mean(), 160)  # 喙尖外的晨光
        self.assertLess(nod[1170:1190, 75:95, 2].mean(), 110)  # 雀头
        # 歪头和点头时喙尖换了位置，不能只烘一块固定暗影。
        tilt = draw(265/30)
        change = np.abs(tilt.astype(float) - nod)
        self.assertGreater(change[1100:1210, 160:235].mean(), 5)

    def test_rail_only_is_the_phone_binary_layout(self):
        out = self.output()
        mobile.main([str(out), '--rail-only'])
        self.assertEqual(list(out.iterdir()), [out / 'rail.bin'])
        rows = np.fromfile(out / 'rail.bin', '<f4').reshape(300, 6)
        self.assertTrue(np.isfinite(rows).all())
        self.assertTrue((rows[:214, 3:] == (2, 0, 0)).all())
        self.assertTrue((rows[238:, 3:] == (-1, 0, 0)).all())
        np.testing.assert_allclose(rows[214], [.505486605, .563786935, .747855382,
                                               1.06442328, .14042328, .004259259], atol=1e-7)
        np.testing.assert_allclose(rows[228], [.504415105, .560924021, .777115307,
                                               .476, .43, .013], atol=1e-7)
        np.testing.assert_allclose(rows[237, 3:], [-.263444444, .56037037, -.021555556], atol=1e-7)
        np.testing.assert_allclose(rows[299, :3], [.500001409, .549131176, .897642066], atol=1e-7)
        self.assertTrue((np.diff(rows[214:, 2]) > 0).all())

    def test_jpeg_follows_the_hem_over_an_empty_table(self):
        folder = self.output() / 'frames'
        mobile.frames(folder, [228, 299])
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ['228.jpg', '299.jpg'])
        _, room = painted.read_art(painted.ROOT, with_plate=False)
        table = painted.kitchen_layer(None, room)
        for f in (228, 299):
            data = np.fromfile(folder / f'{f}.jpg', np.uint8)
            self.assertEqual(data[:2].tobytes(), b'\xff\xd8')
            jpg = cv.imdecode(data, cv.IMREAD_COLOR)
            self.assertEqual(jpg.shape, (960, 540, 3))
            ref = cv.resize(table(f/30), (540, 960), interpolation=cv.INTER_AREA)
            diff = cv.absdiff(jpg, ref).mean(axis=2)
            if f == 228:
                # 帘沿上方 6 到 14 像素仍有帘，下方必须是空桌。
                x = (np.arange(540) + .5) / 540 - .5
                edge = (.476 + .43*x + .013*np.sin(2*np.pi*x)) * 960
                dy = np.arange(960)[:, None] + .5 - edge
                self.assertGreater(diff[(dy < -6) & (dy > -14)].mean(), 12)
                diff = diff[dy > 6]
            self.assertLess(diff.mean(), 4)

    def test_export_preserves_the_stereo_foley(self):
        out = self.output()
        # 仅跳过 300 张画的制作，实际编码并解码默认产物。
        with patch.object(mobile, 'frames'):
            mobile.main([str(out)])
        track = out / 'effects.ogg'
        self.assertEqual(track.read_bytes()[:4], b'OggS')
        pcm = subprocess.check_output([os.environ.get('FFMPEG', 'ffmpeg'), '-v', 'error',
                                       '-nostdin', '-i', str(track), '-f', 'f32le', 'pipe:1'])
        decoded = np.frombuffer(pcm, '<f4').reshape(-1, 2)
        self.assertEqual(decoded.shape, (480000, 2))
        original = cues.sound()
        for ch in (0, 1):
            self.assertGreater(np.corrcoef(decoded[:, ch], original[:, ch])[0, 1], .99)
