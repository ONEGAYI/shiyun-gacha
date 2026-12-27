"""同一条摄影轨迹，画幅为竖屏 9:16。"""
import unittest
from lens import FPS, COUNT, lens, project, width_at, opening, step


class Framing(unittest.TestCase):
    def test_cross_during_veil(self):
        self.assertEqual(COUNT,10*FPS)
        for tick in range(0,COUNT):
            t=tick/FPS
            eye,aim,mm,roll=lens(t)
            x,y=project(t,aim)
            self.assertAlmostEqual(x,.5)
            self.assertAlmostEqual(y,.5)
            self.assertGreater(width_at(t,aim),0)
            if -20<eye[1]<8:
                self.assertGreater(opening(t)[0],55)
                self.assertLess(abs(eye[0]),10)
                self.assertGreater(eye[2],6)
        self.assertLess(lens(6.5)[0][1],-10)
        self.assertGreater(lens(7.17)[0][1],3)
        self.assertEqual(opening(4.5),(0,0))

    def test_portrait(self):
        for t,pt in [(1.5,(-4,-9,8)),(3.85,(0,-22,-6)),(9.5,(0,41,2))]:
            x,y=project(t,pt)
            self.assertTrue(.30<x<.65 and .36<y<.69,(t,x,y))
        self.assertLess(width_at(1.5,(-4,-9,8)),31.)
        self.assertGreater(width_at(9.5,(0,41,2)),24.)
