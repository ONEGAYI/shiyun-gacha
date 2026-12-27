"""验证实拍线索与音画，不要求 Blender。"""
import unittest
from math import dist
import numpy as np
import lens
from cues import leaf, droplet, sound, RATE


class Marks(unittest.TestCase):
    def test_leaf(self):
        self.assertEqual(leaf(0),leaf(2))
        self.assertGreaterEqual(leaf(2)[2],0)
        for i in range(90,151):
            x,y,z,a=leaf(i/30)
            if z<0:
                self.assertLess(y,-16)
        self.assertLess(leaf(3.84)[2],-7)
        self.assertGreater(leaf(3.84)[2],-27)
        self.assertLess(leaf(4.84)[2],-40)

    def test_drop(self):
        for i in range(10):
            self.assertLess(droplet(2.3,i)[3],.001)
            self.assertGreater(droplet(2.76,i)[2],.1)
            self.assertLess(droplet(4.1,i)[3],.001)

    def test_knocks_on_contact(self):
        m=sound()
        for f in (52,62,93):
            at=round(f*RATE/lens.FPS)
            self.assertGreater(abs(m[at-1560:at+1560]).max(),.115,f)

    def test_bed(self):
        m=sound()
        self.assertEqual(m.shape,(lens.COUNT*RATE//lens.FPS,2))
        self.assertLessEqual(abs(m).max(),.82)
        for a,b in ((.5,1.),(2.4,3.3),(3.7,4.3),(5.,6.),(6.3,7.2)):
            self.assertGreater(np.ptp(m[int(a*RATE):int(b*RATE)]),.12)
