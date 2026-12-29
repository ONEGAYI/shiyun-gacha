"""独立检验剥壳后的轮廓和能单独换下来的茶纹，不加载原片或 Blender。"""
import unittest

import numpy as np

import tray_mesh


class TeaEgg(unittest.TestCase):
    def test_hand_peeled_white_keeps_contact_and_a_soft_blunt_end(self):
        # 用光滑的旋转体替代原片，按实际摆盘方式斜卧，含接缝的两列重复点。
        z, angle = np.meshgrid(np.linspace(-1., 1., 41), np.linspace(0., 2*np.pi, 49),
                               indexing="ij")
        r = np.sqrt(1.-z*z)
        points = np.stack([r*np.cos(angle), r*np.sin(angle), 1.3*z], axis=-1).reshape(-1, 3)
        c, s = np.cos(.16), np.sin(.16)
        pose = np.array([[s, 0, c, .2], [0, 1, 0, .1], [-c, 0, s, 1.1], [0, 0, 0, 1]])
        original = points @ pose[:3, :3].T + pose[:3, 3]
        peeled = tray_mesh._egg_white(points, pose)
        self.assertEqual(peeled.shape, original.shape)
        self.assertAlmostEqual(peeled[:, 2].min(), original[:, 2].min())
        self.assertLess(np.linalg.norm(peeled-original, axis=1).max(), .14)

        local = ((peeled-pose[:3, 3]) @ pose[:3, :3]).reshape(*z.shape, 3)
        np.testing.assert_allclose(local[:, 0], local[:, -1], atol=1e-6)
        # 横截面略有扁圆，钝端比尖端丰满，气室那一小块不再鼓成球冠。
        width = np.ptp(local[:, :, :2], axis=1)
        self.assertGreater(np.ptp(width[20]), .015)
        self.assertGreater(width[8].mean(), width[-9].mean())
        height = local[:, :, 2].mean(axis=1)
        self.assertLess(height[1] - height[0], height[-1] - height[-2])

    def test_tea_pools_and_pale_white_survive_downsampling_without_a_seam(self):
        # 保持原槽的 2:1 展开；缩到入格尺度仍有清透的蛋白和深浅两层茶色。
        source = np.full((128, 256, 4), [1., .83, .64, 1.], dtype=np.float32)
        source[::2, 0, :3] = [.52, .21, .08]  # 原片 JPEG 接缝两列并非逐像素相等
        source.setflags(write=False)
        ink = tray_mesh._tea_pattern(source)
        self.assertEqual(ink.shape, source.shape)
        self.assertTrue(((ink >= 0.) & (ink <= 1.)).all())
        np.testing.assert_array_equal(ink[..., 3], source[..., 3])
        np.testing.assert_allclose(ink[:, 0], ink[:, -1], atol=1/255)
        self.assertLess(np.ptp(ink[[0, -1]], axis=1).max(), 1/255)
        small = ink.reshape(32, 4, 64, 4, 4).mean(axis=(1, 3))
        r, g, b = small[4:-4, :, :3].T
        self.assertTrue(((r > g) & (g > b)).all())
        self.assertGreater(np.mean(g > .83), .08)
        self.assertGreater(np.mean(g < .50), .025)
        self.assertGreater(np.mean((g > .55) & (g < .75)), .12)
        # 深色集中在缝心，不能连成整块发黑的碎壳。
        self.assertLess(np.mean(g < .30), .005)


if __name__ == "__main__":
    unittest.main()
