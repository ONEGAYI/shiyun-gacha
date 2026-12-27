"""两版共用的帧号定义。总装按真实遮挡顺序作画。"""
import unittest
import numpy as np
import painted
import lens


class Continuity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frame=staticmethod(painted.sequence(painted.ROOT))

    def test_complete(self):
        last=None
        for f in (0,20,45,74,92,105,125,140,153,165,183,193,205,210,217,232,245,273,299):
            a=self.frame(f)
            self.assertEqual(a.shape,(lens.H,lens.W,3))
            self.assertEqual(a.dtype,np.uint8)
            self.assertGreater(a.std(),3.,f)
            if last is not None:
                self.assertGreater(np.mean(np.abs(a.astype(np.int16)-last)),.34,f)
            last=a

    def test_reveal(self):
        for f in (201,207,212):
            im=self.frame(f)
            patch=im[450:860,215:520]
            self.assertGreater(patch[...,2].mean(),130.,f)
        with self.assertRaises(ValueError):
            self.frame(300)
