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


def grips(f):
    return np.array([lens.project(f/30,(x,-16,0)) for x in (-7.22,-4.58)]) * (720,1280)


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
        for f in range(181,196):
            im = self.frame(f)
            self.assertGreater(np.count_nonzero(im[870:,:300,2] > 150), 3200)
            self.assertTrue((im[:820] == BG).all())
            self.assertTrue((im[:,365:] == BG).all())
            for x,y in np.rint(grips(f)[:1 if f<184 else 2]).astype(int):
                self.assertGreater(np.count_nonzero(im[y-12:y+12,x-15:x+15,2]>170),80,f)
        a = self.frame(116)
        for f in (144,153,170,201,213,280):
            self.assertTrue((self.frame(f)==BG).all(), f)
        self.assertTrue(np.array_equal(a,self.frame(116)))

    def test_peek_has_a_face_and_breast_in_front_of_the_sill(self):
        # A 眼、颊斑、上喙分别染色。只露出旧 C 的半张脸或把 A 按石沿横切都不行。
        a,b,c = [np.full((1672,941,3), 110, np.uint8) for _ in range(3)]
        for x,y,r,color in [(325,421,16,(255,0,0)), (303,465,9,(0,255,0)),
                            (390,397,6,(0,0,255))]:
            cv2.circle(a,(round(x*941/540),round(y*1672/960)),round(r*1.74),color,-1)
        draw = paint_tumble.build((a,b,c))
        for f in range(181,196):
            im = np.zeros((1280,720,3),np.uint8)
            draw(im,f/30)
            (x,y),(u,v) = grips(f)
            # 胸颈随小雀移动：必须有实心的轮廓跨过前沿，而非固定贴住画面左边。
            i = np.arange(0,round(x)-20)
            j = np.rint(y+(i-x)*(v-y)/(u-x)).astype(int)
            across = im[j[:,None]+np.arange(-6,42),i[:,None]].max(axis=2)
            self.assertGreater((across.min(axis=1)>65).sum(),40,f)
            # 趾尖本身有暖色补光；只追踪色卡上未混白的标记。
            mark = im.min(axis=2)<45
            eye,cheek,bill = [np.where((ch>150)&mark) for ch in cv2.split(im)]
            self.assertGreater(eye[0].size,75,f)
            self.assertGreater(cheek[0].size,75,f)
            self.assertGreater(bill[0].size,15,f)
            if f>=188:
                self.assertLess(bill[0].mean(),eye[0].mean(),f)
                self.assertLess(eye[0].mean(),y-25,f)

    def test_claws_stay_attached_from_entry_to_exit(self):
        # 色卡不含背景，脚爪、胫和绒腹必须连成一片，不能凭空淡入两只趾尖。
        a,b,c = [np.full((1672,941,3), 200, np.uint8) for _ in range(3)]
        b[460:490,469:525] = (255,0,0)   # B 钩爪尖
        c[1435:1466,146:210] = (0,255,0) # C 远爪
        draw = paint_tumble.build((a,b,c))
        areas = {}
        for f in range(172,202):
            im = np.zeros((1280,720,3),np.uint8)
            draw(im,f/30)
            mask = (im.max(axis=2)>100).astype(np.uint8)
            n,_,stats,_ = cv2.connectedComponentsWithStats(mask)
            if n<=1:
                continue
            areas[f] = mask.sum()
            self.assertLess(areas[f],.06*mask.size,f)
            # 出画时贴着画框的翘毛末梢可以只剩几十像素。
            self.assertEqual((stats[1:,cv2.CC_STAT_AREA]>60).sum(),1,f)
            # 分开测趾尖，不把越过石沿时正扫过棱线的脚腕当成落点。
            for i,tap in enumerate((181,184)):
                if tap-1 <= f <= 196:
                    x,y = grips(f)[i]
                    j,k = np.where((im[...,i]>160)&(im[...,2]<90))
                    self.assertGreater(j.size,30,(f,i))
                    self.assertLess(abs(k.mean()-x),30,(f,i))
                    if f<tap:
                        self.assertLess(j.mean(),y-18,(f,i))
                    else:
                        self.assertLess(abs(j.mean()-y),14,(f,i))
        first,last = min(areas),max(areas)
        self.assertLess(first,180)
        self.assertGreater(last,196)
        self.assertEqual(list(areas),list(range(first,last+1)))
        self.assertLess(areas[first],2500)
        self.assertLess(areas[last],2500)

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
