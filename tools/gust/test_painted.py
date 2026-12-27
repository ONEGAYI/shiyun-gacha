"""原画分层运动的空间约束，不要求 Blender。"""
import unittest
import numpy as np
import lens
from painted import read_art, kitchen_layer, fan, droplets, ROOT, framing


class Reveal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.art,cls.back=read_art(ROOT)
        cls.draw=staticmethod(kitchen_layer(cls.art[3],cls.back))

    def test_canvas(self):
        self.assertEqual(tuple(im.shape for im in self.art),((1672,941,3),)*4)
        self.assertEqual(self.draw(7.55).shape,(1280,720,3))
        self.assertTrue(np.array_equal(self.draw(9.1),self.draw(9.1)))

    def test_plate_follows(self):
        for f in (222,228,238,250,279,299):
            t=f/30
            # 俯角在满帘内收好，后半程只推焦距，不改变瓷盘长宽比。
            cx,cy,width=framing(t)
            tile=self.draw(t)
            # 盘心是被光照亮的前包子；接触阴影留在盘底之外。
            u,v=round(cx),round(cy)
            r=round(width*10/24)
            self.assertGreater(tile[v-7:v+7,u-7:u+7].mean(),155.)
            self.assertGreater(tile[v,u-r,2],145)
            self.assertLess(tile[v+round(.88*r),u].mean(),tile[v,u].mean())

    def test_cover_and_tracking(self):
        from painted import arrive
        self.assertEqual(arrive(200/30),(200/30,0))
        self.assertEqual(arrive(213/30),(10.,1.))
        self.assertGreater(arrive(7.66)[1],0)
        remaining=[arrive(i/30)[1] for i in range(213,301)]
        self.assertTrue(all(a>b for a,b in zip(remaining,remaining[1:])))
        self.assertEqual(arrive(10.),(10.,0.))

    def test_slow_push_is_shared(self):
        # 看同一个包子、盘沿与桌面木纹。不能揭幕后还在改变食物的长宽比。
        import cv2
        sift=cv2.SIFT_create(contrastThreshold=.013)
        def marks(f):
            return sift.detectAndCompute(cv2.cvtColor(self.draw(f/30),cv2.COLOR_BGR2GRAY),None)
        k1,d1=marks(299)
        for f,low,high in ((218,1.16,1.22),(228,1.125,1.18),(238,1.09,1.15),
                           (249,1.06,1.12),(268,1.025,1.066),(285,1.002,1.024)):
            k0,d0=marks(f)
            pairs=[(k0[m.queryIdx].pt,k1[m.trainIdx].pt)
                   for m,n in cv2.BFMatcher().knnMatch(d0,d1,k=2) if m.distance<.75*n.distance]
            scales=[]
            for name,x0,x1,y0,y1 in [('bao',250,450,651,805),('plate',136,583,580,850),
                                      ('table',216,663,918,1168),('room',30,679,20,280)]:
                points=np.float32([(a,b) for a,b in pairs if x0<a[0]<x1 and y0<a[1]<y1])
                self.assertGreaterEqual(len(points),8,(f,name))
                mat,ok=cv2.estimateAffine2D(points[:,0].copy(),points[:,1].copy(),ransacReprojThreshold=1.8)
                self.assertGreaterEqual(ok.sum(),7,(f,name))
                sx,sy=np.linalg.norm(mat[:,:2],axis=0)
                self.assertTrue(low<sx<high and low<sy<high,(f,name,sx,sy))
                self.assertLess(abs(sx-sy),.004,(f,name))
                scales.append((sx+sy)*.5)
            self.assertLess(np.ptp(scales),.0045,(f,scales))

    def test_leaf_and_glints(self):
        for f in (45,81,109):
            blank=np.zeros((1280,720,3),np.uint8)
            fan(blank,f/30)
            self.assertGreater(np.count_nonzero(blank),200)
        blank=np.zeros((1280,720,3),np.uint8)
        droplets(blank,2.77)
        self.assertGreater(blank.max(),120)

    def test_bird_shadow_on_table(self):
        from painted import shadow
        for f in (260,271,283,299):
            m=shadow(f/30)
            # 喙和两根翘毛在桌上留位置，不被底边切掉。
            self.assertGreater(np.where(m[1080:1230]>.4)[1].max(),205)
            self.assertLess(np.where(m>.25)[0].min(),1074)
            self.assertLess(m[:970].max(),.02)

    def test_silhouette_is_legible(self):
        from painted import shadow
        for f in (267,279,290,299):
            t=f/30
            a=shadow(t)
            photo=self.draw(t)
            # 喙尖附近的阴影外侧必须是受光木纹，不得同深色花棂融成一块。
            j,i=np.where((a>.5) & (np.indices(a.shape)[0]<1200))
            y,x=j[i.argmax()],i.max()
            sun=photo[y-6:y+6,x+8:x+22]
            self.assertGreater(sun.mean(),156,(f,x,y,sun.mean()))

    def test_linear_motion_in_kitchen(self):
        # 停盘仍有上升热气和窗影，不回放冻结尾帧。
        before=self.draw(9.7)
        after=self.draw(9.93)
        self.assertGreater(np.mean(np.abs(before.astype(float)-after)),.28)
