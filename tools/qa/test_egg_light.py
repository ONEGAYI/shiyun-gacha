"""茶叶蛋釉光。设 EGG_F683 为 V16.1 真机导出的 720×1600 末帧再验成像。"""
import os
from pathlib import Path
import re
import subprocess
import unittest


class EggLightTest(unittest.TestCase):
    def test_sheen_power_avoids_zero_and_preserves_highlight(self):
        mat = Path(__file__).resolve().parents[2] / 'app/src/main/materials/models.mat'
        egg = mat.read_text(encoding='utf-8').split('vec3 marbledEgg(')[1].split('vec3 saucer(')[0]
        # 在半向量背面也给 pow 严格正的底数。检验实际着色器里的下界和指数。
        expr = re.search(r'float sheen\s*=\s*pow\(max\(([.\d]+),dot\(g,.*?\)\),([.\d]+)\);', egg)
        self.assertIsNotNone(expr)
        floor, exponent = map(float, expr.groups())
        self.assertGreater(floor, 0.)
        for i in range(-1024, 1025):
            x = i / 1024
            self.assertAlmostEqual(max(floor, x)**exponent, max(0., x)**49, delta=1e-12)

    @unittest.skipUnless(os.getenv('EGG_F683'), '未指定真机末帧 EGG_F683')
    def test_phone_egg_and_porcelain(self):
        gray = subprocess.check_output([
            os.getenv('MAGICK', 'magick'), os.environ['EGG_F683'],
            '-colorspace', 'gray', '-depth', '8', 'gray:-'])
        self.assertEqual(len(gray), 720 * 1600)

        def patch(x, y, w, h):
            return sorted(gray[j * 720 + i] for j in range(y, y+h) for i in range(x, x+w))

        # 左窗光、右釉光、卤纹与碟心软影须同时存在，避免整片提亮。
        self.assertGreater(patch(235, 822, 48, 90)[-100], 230)
        self.assertGreater(patch(401, 780, 134, 117)[-500], 235)
        tea = patch(290, 900, 174, 125)
        self.assertGreater(tea[-300] - tea[300], 60)
        self.assertGreater(patch(150, 1105, 76, 15)[570] - patch(310, 1105, 117, 15)[877], 24)
        # 缺陷帧在整个蛋区有 10256 个近黑像素，容许少量深色茶纹。
        self.assertLess(sum(v < 48 for v in patch(165, 745, 450, 365)), 100)


if __name__ == '__main__':
    unittest.main()
