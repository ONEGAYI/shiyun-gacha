"""开场像素契约。用桌面 OpenGL 运行原 GLSL，画面为 720×1600，无需相机或模拟器。"""
from pathlib import Path
import sys
import unittest

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]


def bands(image, y):
    """在天空下半部横截两筷，记录红棕杆身在第 y 行覆盖的区间。"""
    row = image.crop((0, y, 720, y+1))
    spans = []
    for i, (r, g, b) in enumerate(row.getdata()):
        if r > g * 1.25 and r > b * 1.05:
            if not spans or i - spans[-1][1] > 2:
                spans.append([i, i])
            spans[-1][1] = i
    return [(l, r) for l, r in spans if r - l > 5]


def green(image):
    red, g, blue = image.split()
    return ImageChops.subtract(g, ImageChops.lighter(red, blue)).point(lambda p: 255 if p > 36 else 0)


@unittest.skipUnless(sys.platform == 'win32' and sys.maxsize > 2**32, '需 64 位 Windows OpenGL')
class Opening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if __package__:
            from .render import Stage
        else:
            from render import Stage
        cls.stage = Stage(ROOT)
        cls.addClassCleanup(cls.stage.close)

    def test_three_openings(self):
        for cut in (1, 2, 3):
            image = self.stage.frame(cut, 34)
            self.assertEqual(2, len(bands(image, 810)), cut)
            self.assertGreater(image.crop((0, 0, 720, 640)).getextrema()[0][1], 190)
            if cut != 3:
                self.assertFalse(green(image).getbbox())

    def test_click(self):
        for cut in (1, 2):
            def gap(n):
                a, b = bands(self.stage.frame(cut, n), 810)
                return b[0] - a[1]
            self.assertGreater(gap(40) - gap(46), 15, cut)
            self.assertGreater(gap(53) - gap(46), 10, cut)

    def test_aligned_contact(self):
        # 墩筷时两尖齐平贴紧，最末行圆角上方不再漏天色。
        image = self.stage.frame(1, 46)
        self.assertEqual(1, len(bands(image, 1252)))
        for x in (266, 280):
            r, g, _ = image.getpixel((x, 1255))
            self.assertGreater(r, 1.25*g)

    def test_onion(self):
        for n in range(22, 81):
            mask = green(self.stage.frame(3, n))
            box = mask.getbbox()
            self.assertIsNotNone(box, n)
            l, t, r, b = box
            self.assertGreater(r-l, 26, n)
            self.assertGreater(b-t, 18, n)
            self.assertFalse(mask.getpixel(((l+r)//2, (t+b)//2)), n)
            if n == 80:
                self.assertAlmostEqual(320, (l+r)/2, delta=35)
                self.assertAlmostEqual(670, (t+b)/2, delta=35)

    def test_handoff(self):
        background = Image.new('RGB', (720, 1600), (64, 92, 124))
        for cut in (1, 2, 3):
            for n in (92, 97):
                diff = ImageChops.difference(background, self.stage.frame(cut, n))
                self.assertIsNone(diff.getbbox(), (cut, n))


if __name__ == '__main__':
    unittest.main()
