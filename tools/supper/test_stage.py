"""同一餐具不可在四片里改变口径或落点。"""
import unittest
import numpy as np
from stage import assets, sound


class CommonPlate(unittest.TestCase):
    def test_art(self):
        table,empty,full=assets()
        self.assertEqual(table.shape,(1280,720,3))
        for bowl in (empty,full):
            self.assertEqual(bowl.shape,(460,640,4))
            self.assertEqual(bowl.dtype,np.uint8)
            y,x=np.where(bowl[:,:,3]>128)
            self.assertLess(abs(x.min()-35),3)
            self.assertLess(abs(x.max()-604),3)
            self.assertLess(abs(y.max()-420),3)
            self.assertGreater(bowl[228,320,3],240)
        self.assertGreater(np.abs(empty[180:280,160:500,:3].astype(float)-
                                   full[180:280,160:500,:3]).mean(),20)

    def test_duration(self):
        bus=sound(lambda m: m.air(.24,.41,-13,(90,700)))
        self.assertEqual(bus.shape,(432000,2))
        self.assertTrue(np.isfinite(bus).all())
        self.assertLess(abs(bus).max(),.9)
