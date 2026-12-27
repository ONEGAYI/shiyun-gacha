"""以真实世界坐标检查入窗、入席及同一餐位的关系。"""
import unittest
import numpy as np

from motion import mount, rig, frame_point, SPOON, DISH, DURATION, FPS


class SharedTable(unittest.TestCase):
    def test_window_is_in_front_of_table_and_passed_once(self):
        pts = np.array([rig("B", i/FPS).eye for i in range(194, 392)])
        i, = np.flatnonzero(np.diff(np.signbit(pts[:,1]+78)))
        x, _, z = pts[i]
        self.assertLess(abs(x), 56)
        self.assertTrue(10 < z < 100)
        self.assertLessEqual(np.max(np.diff(pts[:,1], axis=0)), 8.)
        self.assertTrue((pts[pts[:,1] > -80,2] > 6.).all())

    def test_spoon_and_dish_keep_rigid_distance(self):
        d = np.linalg.norm(np.subtract(SPOON, DISH))
        for t in (4.3, 5.2, 6., 6.5, 6.9, 7.7, 8.9):
            self.assertAlmostEqual(np.linalg.norm(mount(t,SPOON)-mount(t,DISH)), d)
            self.assertTrue(0 <= mount(t, DISH)[2] < 2.5)
        self.assertTrue(np.allclose(mount(9.,DISH), mount(7.6,DISH)))

    def test_a_river_and_teaspoon_share_the_same_target(self):
        a = rig("A", 4.30)
        heart = mount(4.3, SPOON)+[0.,0.,.42]
        xy = frame_point(a, heart)
        np.testing.assert_allclose(xy, (270,600),atol=1)
        self.assertLess(np.linalg.norm(a.eye - heart), 9.)
        delta = [np.linalg.norm(rig("A", i/FPS).eye - mount(i/FPS, SPOON))
                 for i in range(264,344)]
        self.assertTrue(np.all(np.diff(delta)>-.001))
        self.assertGreater(delta[-1], delta[0]*3)

    def test_final_frame_centres_food_and_leaves_space_for_title(self):
        for t in np.arange(6.85, DURATION, .2):
            a,b = rig("A",t),rig("B",t)
            np.testing.assert_allclose(a.eye,b.eye,atol=.001)
            np.testing.assert_allclose(a.aim,b.aim,atol=.001)
            dish=mount(t,DISH)
            x,y=frame_point(a, dish+[0.,0.,5.2])
            self.assertLess(abs(x-270),56)
            self.assertTrue(602 < y < 834)
            # 收势保留匙心与佩边；不能把本次故事的源头裁去一半。
            left,_=frame_point(a,mount(t,SPOON+[-2.25,0.,1.7]))
            self.assertGreater(left, 4.)
            self.assertGreater(frame_point(a, dish+[0.,8.,6.65])[1],405)
            self.assertGreater(frame_point(a, dish+[8.7,0.,5.])[0]
                               -frame_point(a, dish+[-8.7,0.,5.])[0],286)


if __name__ == "__main__":
    unittest.main()
