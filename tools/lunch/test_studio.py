import unittest
from studio import Studio
import numpy as np

class PublicCamera(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = Studio()

    def test_api_and_independent_props(self):
        base=self.scene.base(0.)
        self.assertEqual(((540,1200),'RGB'), (base.size,base.mode))
        no=self.scene.base(0.,spoon=False)
        self.assertGreater(np.count_nonzero(np.array(base)!=np.array(no)),1800)
        self.scene.spoon(no,417,910)
        self.assertTrue(np.array_equal(np.array(base),np.array(no)))

    def test_spoon_takes_all_of_the_island_without_the_flowers(self):
        from studio import MARKET, lunch_meshes, unpack
        v, _, _, _ = unpack(MARKET/'atlunch.glb')
        self.assertEqual(len(self.scene.scoop[0]),len(v)-2*8*17-2*8*15)
        self.assertEqual(lunch_meshes(272+13*105+240),(272,272+13*105))
        # 两个物件来自同一张釉色图集。分岛不再反复解析、解压大贴图。
        self.assertIs(self.scene.chop[3],self.scene.scoop[3])

    def test_hero_is_repeatable_across_seeks(self):
        im=self.scene.final(.9)
        self.assertEqual(self.scene.final(2.15).size,im.size)
        self.assertTrue(np.array_equal(np.array(im),np.array(self.scene.final(.9))))
        self.assertGreater(np.asarray(im.crop((95,550,445,795))).std(),20)

if __name__=='__main__':
    unittest.main()
