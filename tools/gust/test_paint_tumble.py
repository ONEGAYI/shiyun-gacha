"""python -B tools/gust/test_paint_tumble.py [V25 原画目录]"""
from pathlib import Path
import sys
import unittest

import lens
import paint_tumble
import cv2
import numpy as np

ART = Path("D:/CODE/Project/_Artifacts/shiyun-gacha/v25/keyframes")
BG = (93, 101, 99)


class PaintedBird(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv2.setNumThreads(1)
        art = tuple(cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
                    for path in sorted(ART.glob('*.png')))
        for image in art:
            image.setflags(write=False)
        cls.draw = staticmethod(paint_tumble.build(art))

    def frame(self, f):
        im = np.full((1280,720,3), BG, np.uint8)
        self.draw(im, f/30)
        return im

    def test_warm_hook_is_visible_above_and_below_the_edge(self):
        for f in (93, 98, 100, 108, 116, 121, 129, 130):
            t = f/30
            x,y = np.rint(np.array(lens.project(t,(0,-16,0))) * [720,1280]).astype(int)
            im = self.frame(f)
            patch = im[y-23:y+27,x-32:x+32].astype(np.int16)
            warm = (patch[:,:,2] - patch[:,:,0] > 62) & (patch[:,:,2] > 168)
            self.assertGreater(warm[:23].sum(), 35, f)
            self.assertGreater(warm[23:].sum(), 35, f)

    def test_head_and_wings_follow_the_arc(self):
        for f in (16,45,52,62,73,83,94,100,108,116,124,132):
            im = self.frame(f)
            y,x = np.where(im[:,:,2].astype(int)-im[:,:,0] > 36)
            self.assertGreater(x.size, 25000, f)
            self.assertGreater(np.ptp(x), 290, f)
            self.assertGreater(np.ptp(y), 215, f)
        for f in (52,62):
            # 中框前两次喙尖真正抵达，不是头在原处点两下。
            tip = self.frame(f)[531:549,514:530]
            self.assertGreater((tip.max(axis=2)<85).sum(), 3)

    def test_return_peeks_only_in_the_corner(self):
        for f in (181,182,184,186,190,194,195):
            im = self.frame(f)
            self.assertGreater(np.count_nonzero(im[870:,:300,2] > 150), 3200)
            self.assertTrue((im[:820] == BG).all())
            self.assertTrue((im[:,365:] == BG).all())
            points = np.array([lens.project(f/30,(x,-16,0)) for x in (-7.22,-4.58)]) * (720,1280)
            for x,y in np.rint(points[:1 if f<184 else 2]).astype(int):
                self.assertGreater(np.count_nonzero(im[y-12:y+12,x-15:x+15,2]>170),80,f)
            # 从台下探头时，斜沿与额头之间不能透出一条背景。
            (x,y),(u,v) = points
            i = np.arange(6,80)
            j = np.rint(y+(i-x)*(v-y)/(u-x)-3).astype(int)
            self.assertLess(np.sum((im[j,i]==BG).all(axis=1)),4,f)
        a = self.frame(116)
        for f in (144,153,170,201,213,280):
            self.assertTrue((self.frame(f)==BG).all(), f)
        self.assertTrue(np.array_equal(a,self.frame(116)))

    def test_spread_wing_has_no_pale_wall_fringe(self):
        for f in (100,108,115,124):
            wing = self.frame(f)[500:815,540:].astype(int)
            gray = (abs(wing[:,:,2]-wing[:,:,0])<14) & (wing[:,:,0]>125)
            self.assertLess(gray.sum(),100,f)

    def test_near_wing_takes_over_the_fold_then_masks_the_turn(self):
        # 对原画层着色追踪：红=旧折翼，绿=两张脸的眼区，蓝=胸前换面的区域。
        a,b,c,d = [np.full((1672,941,3), (70,100,157), np.uint8) for _ in range(4)]
        def mark(img, x, y, radius, channel):
            cv2.circle(img,(round(x*941/540),round(y*1672/960)),round(radius*1.74),
                       tuple(255 if j==channel else 0 for j in range(3)),-1)
        mark(a,171,546,30,2)
        mark(a,325,421,18,1)
        mark(b,321,649,17,1)
        mark(a,229,562,19,0)
        mark(b,221,476,19,0)
        draw = paint_tumble.build((a,b,c,d))
        def exposed(f):
            im = np.zeros((1280,720,3),np.uint8)
            draw(im, f/30)
            return np.sum(im>220,axis=(0,1))
        probes = {f:exposed(f) for f in (83,89,90,91,92,93,96)}
        print("old wing F83,89–92:",[int(probes[f][2]) for f in (83,89,90,91,92)])
        print("chest/eye F92,93,96:",[probes[f][:2].tolist() for f in (92,93,96)])
        self.assertGreater(probes[83][2],500)
        for f in range(89,93):
            self.assertLess(probes[f][2],100,f)
        for f in (92,93):
            chest, eye, _ = probes[f]
            self.assertLess(eye,15,f)
            self.assertLess(chest,200,f)
        self.assertGreater(probes[96][1],500)


if __name__ == "__main__":
    if len(sys.argv)>1:
        ART = Path(sys.argv.pop(1))
    unittest.main()
