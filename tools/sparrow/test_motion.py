"""Quick sweeps in centimetres and seconds (no bpy required)."""
from math import dist, sin, cos, radians
import unittest
from motion import pose, camera, pin, streamer

class Contact(unittest.TestCase):
    def test_claws_and_beak(self):
        for f in range(26,70):
            p=pose(f/30)
            for foot,station in zip(p.feet,(16,11.5)):
                self.assertLess(dist(foot,pin(p.angle,station)),.001)
        for t in (1.70,2.07,2.53):
            p=pose(t)
            self.assertAlmostEqual(p.body[1]+9.5*sin(radians(p.yaw)),0.,places=3)

    def test_third_peck_moves_weight(self):
        p=pose(2.42)
        self.assertLess(max(p.grip),.01)
        self.assertGreater(p.feet[0][2]-pin(p.angle,16)[2],4.)
        for f in range(77,95):
            p=pose(f/30)
            for foot,station in zip(p.feet,(19.,14.5)):
                self.assertLess(dist(foot,pin(p.angle,station)),.001)
        self.assertGreater(pose(2.70).angle,12.)
        self.assertLess(pose(2.55).squash,.95)

    def test_no_crossed_legs_looking_in(self):
        for t in (1.7,2.07,2.53,6.95):
            p=pose(t)
            self.assertGreater(p.feet[0][0],p.feet[1][0])

    def test_catch_and_fall(self):
        self.assertLess(pose(3.65).grip[1],.1)
        for t in (3.6,3.85,4.1,4.25):
            p=pose(t)
            self.assertLess(dist(p.feet[0],pin(p.angle,20.05)),.001)
            self.assertEqual(p.grip[0],1.)
        self.assertGreater(pose(4.05).body[2],pose(3.85).body[2])
        a,b,c=[pose(t).body[2] for t in (4.42,4.52,4.62)]
        self.assertAlmostEqual((a-2*b+c)/.01,-981.,places=2)
        self.assertLess(pose(4.82).body[2],-10)

    def test_sash_cannot_hit_bird_or_camera(self):
        for f in range(270):
            t=f/30
            p=pose(t)
            if p.opening>0:
                self.assertGreater(pin(p.angle,-9)[2],37.5)
                self.assertGreater(t,5.15)
                self.assertGreater(pose(5.1).gust,0)
                for pt in (p.body,camera(t)[0]):
                    x,y,z=pt
                    r=radians(p.opening)
                    across=(42-x)*cos(r)-y*sin(r)
                    front=(42-x)*sin(r)+y*cos(r)
                    if 0 <= across <= 66 and z>-6:
                        self.assertGreater(abs(front),6.,(t,pt))
        self.assertGreater(pose(6.7).opening,70)

    def test_outside_sill(self):
        for f in range(127,208):
            x,y,z=pose(f/30).body
            if -6<z<5.5:
                self.assertLess(y,-15.,f)
        for f in range(147,187):
            self.assertLess(pose(f/30).body[2],-50,f)

    def test_hem_above_sill(self):
        for f in range(138,192):
            for x,y,z in streamer(f/30):
                if -10<y<10:
                    self.assertGreater(z,1., f)

    def test_wipe_nearly_reaches_optics(self):
        self.assertLess(min(dist(camera(f/30)[0],streamer(f/30)[-1])
                            for f in range(175,190)),3.)

    def test_reveal_stays_in_front(self):
        # 掠镜后带尾在镜头前逐渐露出桌面，不能直接穿过光心消失。
        partial=[]
        for f in range(183,194):
            xyz,target,lens,_=camera(f/30)
            tip=streamer(f/30)[-1]
            depth=tip[1]-xyz[1]
            if depth>1.:
                mid=xyz[2]+depth*(target[2]-xyz[2])/(target[1]-xyz[1])
                y=.5-(tip[2]-mid)*lens/(80*depth)
                if .06<y<.94:
                    partial.append(y)
        self.assertGreaterEqual(len(partial),3,partial)
        self.assertGreater(max(partial)-partial[-1],.48,partial)

    def test_fabric_pass(self):
        self.assertLess(min(v[1] for v in streamer(6.25)),-38)
        self.assertTrue(all(v[1]>0 for v in streamer(4.5)))
        for t in (5.2,5.8,6.25,6.5,7):
            ribbon=streamer(t)
            self.assertAlmostEqual(sum(map(dist,ribbon,ribbon[1:])),56.,places=2)
