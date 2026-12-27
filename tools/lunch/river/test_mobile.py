"""手机用的场景不携带固定菜。检查摄影表和独听声轨，而不是用视频对时。"""
import unittest
import numpy as np

from motion import FPS, DISH, rig, mount, frame_point
import compose
import mobile


class MobileTest(unittest.TestCase):
    def test_plate_foot_rim_and_tall_glass_follow_a_camera(self):
        rows = mobile.camera()
        self.assertEqual((318, 7), rows.shape)
        for i in range(291, 521, 3):
            t = i / FPS
            x, y, width, pitch, yaw, roll, depth = rows[i - 258]
            self.assertGreater(depth, 1.)
            # TrayGLCamera 的 Rx Rz Ry，右手系，盘面朝 +Y，近侧朝 +Z。
            def turn(axis, angle):
                a = np.deg2rad(float(angle))
                c, s = np.cos(a), np.sin(a)
                return np.roll(np.roll([[1, 0, 0], [0, c, -s], [0, s, c]], axis, 0), axis, 1)
            eye = turn(0, pitch) @ turn(2, roll) @ turn(1, yaw)
            for p in ([0, 0, 0], [.5, .1, 0], [0, .65, .1], [-.23, .12, -.38]):
                u, v, z = eye @ p
                gl = [180, 400] + (np.array([x - 180, y - 400]) +
                                    np.array([u, -v]) * width) * depth / (depth - z)
                pos = DISH + 16.8 * np.array([p[0], -p[2], p[1]])
                expected = frame_point(rig('A', t), mount(t, pos)) / 1.5
                np.testing.assert_allclose(gl, expected, atol=.002)

    def test_original_sound_and_switches(self):
        stems = mobile.sounds()
        self.assertEqual(set(stems), {'mix', 'music', 'effects'})
        np.testing.assert_array_equal(stems['mix'], compose.mixdown('A'))
        np.testing.assert_allclose(stems['effects'] + stems['music'], stems['mix'], atol=1.e-7)
        for name, raw in (('music', compose.score()), ('effects', compose.track('A'))):
            self.assertEqual((460800, 2), stems[name].shape)
            self.assertGreater(np.corrcoef(raw.ravel(), stems[name].ravel())[0, 1], .97)

    def test_sparse_views_do_not_include_a_dish(self):
        opts = mobile.settings(None)
        self.assertTrue(opts.empty)
        self.assertEqual(opts.shot, 'A')
        self.assertEqual(mobile.VIEWS[0], 258)
        self.assertLess(len(mobile.VIEWS), 16)
        self.assertGreaterEqual(mobile.VIEWS[-1], 535)

    def test_gilt_leaf_and_bridge_share_the_canal_then_meet_the_spoon(self):
        river = mobile.river()
        self.assertTrue(np.isfinite(river).all())
        np.testing.assert_allclose(river[258, :5], [353, 732, 87, 350, .48])
        self.assertGreater(river[0, 7], 30)
        self.assertGreater(river[186, 7], 4)
        self.assertLess(river[258, 7], 0)
        self.assertTrue(np.all(np.diff(river[:, 7]) <= 0))
        # 原镜头贴釉时 F31→32 下坠 14.64 个传感器像素，换算到手机是 9.76。
        from porcelain_in import _leaf
        expected = [_leaf(i / FPS) for i in range(148)]
        np.testing.assert_allclose(river[:148, :5], expected, atol=.0001)
        phone = river[:, :2] * (360 / 540)
        self.assertLess(np.max(np.abs(np.diff(phone, axis=0))), 14)

    def test_reprojected_edge_never_leaves_a_strip_of_empty_screen(self):
        # 7.58→8.22 s 抬升机位时，远机位的重投影在画框底部会短 68 px。
        p = np.stack(np.meshgrid(np.linspace(-86, 626, mobile.NX+1),
                                 np.linspace(-190, 1132, mobile.NY+1)), -1)
        mobile.cover(p)
        self.assertGreater(p[-1, :, 1].min(), 1200)
        self.assertTrue((np.diff(p[:, :, 1], axis=0) > 0).all())
        self.assertEqual(p[30, 8, 1], 471)
