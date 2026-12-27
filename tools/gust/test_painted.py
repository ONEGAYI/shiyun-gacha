"""原画分层运动的空间约束，不要求 Blender。"""
import unittest
import numpy as np
import lens
from painted import read_art, kitchen_layer, fan, droplets, ROOT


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
            x,y=lens.project(t,(0,41,.2))
            tile=self.draw(t)
            # 盘心是被光照亮的前包子；接触阴影留在盘底之外。
            u,v=round(x*lens.W),round(y*lens.H)
            r=round(10*lens.W/lens.width_at(t,(0,41,0)))
            self.assertGreater(tile[v-7:v+7,u-7:u+7].mean(),155.)
            self.assertGreater(tile[v,u-r,2],145)
            self.assertLess(tile[v+round(.88*r),u].mean(),tile[v,u].mean())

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
