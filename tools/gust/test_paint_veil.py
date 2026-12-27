"""python -B -m unittest discover -s tools/gust -p test_paint_veil.py"""
import unittest

import cv2
import numpy as np

import lens
import paint_veil


def swatch():
    """用有经纬的样布代替原画。非帘区域涂纯蓝，防止取进鸟、窗棂和石台。"""
    y, x = np.mgrid[:1672, :941].astype(np.float32)
    x *= 540/941
    y *= 960/1672
    c = np.stack([120+36*np.sin(y*.1), 160+32*np.sin(x*.1), 220+.05*x], -1).astype('uint8')
    hem = np.interp(x, [0, 50, 100, 150, 200, 250, 300, 350, 400, 450, 540],
                   [587, 595, 628, 674, 717, 756, 789, 820, 850, 870, 888])
    c[(y > hem) | ((x > 478) & (y < 560)) | (y < 153) | ((x < 77) & (y < 202))] = (255, 0, 0)
    c.flags.writeable = False
    blank = np.zeros_like(c)
    blank.flags.writeable = False
    return blank, blank, c, blank


class PaintedVeil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.layers = paint_veil.build(swatch())

    def frame(self, f, passes=(0, 1), value=0):
        im = np.full((lens.H, lens.W, 3), value, 'uint8')
        for i in passes:
            self.layers[i](im, f/lens.FPS)
        return im

    def test_cloth_only_and_rewind(self):
        saved = self.frame(191)
        for f in (0, 48, 96, 140, 158, 169, 178, 186, 195, 198, 200, 201, 208, 213):
            cloth = self.frame(f)
            self.assertGreater(cloth[..., 1].min(), 42, f)
            self.assertTrue(np.array_equal(cloth, self.frame(f, value=255)), ('提前漏餐', f))
        self.assertTrue(np.array_equal(saved, self.frame(191)))

    def test_free_hem_overlaps_sill(self):
        # 下摆先探过窗台。前幅不能被上方仍困在窗扇间的窄遮罩切去一角。
        for f in range(176,184):
            hem,slope,bend=lens.dolly(f,paint_veil.EDGE)
            im=self.frame(f,(1,))
            xs=np.arange(540,716,4)
            u=xs/lens.W
            ys=((hem+slope*(u-.5)+bend*np.sin(2*np.pi*(u-.5)))*lens.H).astype(int)
            self.assertGreater(im[ys-8,xs,1].min(),40,f)
            self.assertEqual(im[ys+8,xs,1].max(),0,f)

    def test_bird_returns_below_the_arch(self):
        for f in (0, 138, 150):
            self.assertFalse(self.frame(f, (1,)).any(), f)
        for f in (185, 189, 193, 196):
            front = self.frame(f, (1,))
            self.assertFalse(front[1000:1150, 60:175].any(), f)
            self.assertTrue(front[640, 360].any(), f)

    def test_unbroken_motion_over_the_lens(self):
        prev = None
        for f in range(201, 214):
            cloth = self.frame(f, (1,))
            self.assertGreater(cloth[..., 1].min(), 42, f)
            if prev is not None:
                delta = cv2.absdiff(prev, cloth)
                self.assertGreater(delta.mean(), .8, ('停住', f))
                self.assertLess(delta.mean(), 23, ('跳变', f))
            prev = cloth

    def test_reveal_once_from_lower_left(self):
        prev = np.ones((lens.H, lens.W), bool)
        for f in [*range(214, 239), 245, 268, 299]:
            mask = self.frame(f)[..., 1] > 46
            self.assertFalse((mask & ~prev).any(), ('返场', f))
            self.assertLess((prev & ~mask).mean(), .105, ('跳切', f))
            if f == 223:
                self.assertLess(mask[:, 30].mean(), mask[:, -30].mean()-.18)
            if f in (214, 220, 228, 234, 238):
                target = {214: .999, 220: .856, 228: .476, 234: .138, 238: 0}[f]
                self.assertAlmostEqual(mask.mean(), target, delta=.04, msg=f)
            if f >= 238:
                self.assertFalse(mask.any(), f)
            prev = mask


if __name__ == '__main__':
    unittest.main()
