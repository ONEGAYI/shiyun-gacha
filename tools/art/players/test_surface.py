"""复核生成网格的实际遮挡与图集亮度。用 SHIYUN_STAGE 指向待检舞台。"""
import unittest

import numpy as np

from check import mesh, STAGE


class SurfaceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lid = mesh(STAGE / 'acting/lid.glb')

    def test_handle_seated_above_underweave(self):
        p, uv, _, _ = self.lid
        handle = p[(uv[:, 0] > 1664/2048) & (uv[:, 1] < 1248/3840)]
        # 提梁脚下的篾底 y=1.068–1.087；梁脚应插入夹层，但不穿底。
        self.assertTrue(1.087 < handle[:, 1].min() < 1.096, handle[:, 1].min())

    def test_handle_holes_not_baked_into_atlas(self):
        luma = np.asarray(self.lid[3].convert('L'))
        for x in (753, 1039):
            foot = luma[2939:2949, x-5:x+5]
            surround = luma[2908:2980, x-36:x+36]
            self.assertGreater(foot.mean()/surround.mean(), .84)

    def test_back_blocks_light(self):
        # 沿盖背正交射线扫描；只看底面，不允许穿缝看见亮天或盖顶贴图。
        p, uv, f, _ = self.lid
        back = p[f[np.all(uv[f, 1] > 2048/3840, axis=1)]][:, :, (0, 2)]
        leaks = 0
        for z in np.linspace(-.79, .79, 81) + .00013:
            a = back[(back[:, :, 1].min(1) <= z) & (back[:, :, 1].max(1) > z)]
            b = np.roll(a, -1, axis=1)
            crosses = (a[:, :, 1] <= z) != (b[:, :, 1] <= z)
            a, b = a[crosses], b[crosses]
            x = (a[:, 0] + (z-a[:, 1]) * (b[:, 0]-a[:, 0])/(b[:, 1]-a[:, 1])).reshape(-1, 2)
            x.sort(axis=1)
            samples = np.linspace(-.85, .85, 1701)
            depth = np.searchsorted(np.sort(x[:, 0]), samples) - np.searchsorted(np.sort(x[:, 1]), samples)
            leaks += np.count_nonzero((depth == 0) & (samples**2+z*z < .85**2))
        self.assertEqual(leaks, 0)

    def test_lip_overlaps_basket_at_strike(self):
        p, _, _, _ = self.lid
        lip = p[(p[:, 1] < .90) & (np.linalg.norm(p[:, (0, 2)], axis=1) < .93)]
        self.assertGreaterEqual(len(lip), 120)
        row = np.fromfile(STAGE/'acting/acting.bin', '<f4', count=93)
        lid = row[29:45].reshape(4, 4)
        world = lip @ lid[:3, :3] + lid[3, :3]
        self.assertLess(world[:, 1].max(), .931)
        self.assertGreater(lip[:, 1].min(), .830)

    def test_no_precast_shadows(self):
        for name, top, size in [('shell', 832, 1280), ('plate', 0, 896)]:
            with self.subTest(name=name):
                img = mesh(STAGE / ('acting/'+name+'.glb'))[-1]
                light = np.asarray(img.crop((0, top, size, top+size)).convert('L'))
                axis = (np.arange(size)+.5)/size - .5
                r = np.hypot(axis[:, None], axis)
                # 屉心和白瓷心不能预先印上未来道具的阴影；参考圈避开青花。
                ratio = light[r < .08].mean()/light[(r > .21) & (r < .27)].mean()
                self.assertGreater(ratio, .90, ratio)


class TeaEggTest(unittest.TestCase):
    def test_tea_stain_keeps_cream_and_dark_veins(self):
        img = mesh(STAGE / 'acting/egg.glb')[-1]
        luma = np.asarray(img.convert('L'))
        self.assertGreater(np.percentile(luma, 85), 197)
        self.assertLess(np.percentile(luma, 3), 125)

    def test_fine_veins_across_light_areas(self):
        # 避开球极，检测浅茶色窄线：比两侧相距 4 像素的蛋白都暗，不算主裂缝。
        luma = np.asarray(mesh(STAGE / 'acting/egg.glb')[-1].convert('L'), float)[80:-80]
        pale = (luma > 165) & (luma < 203)
        depth = np.maximum.reduce([
            np.minimum(np.roll(luma, -4, axis), np.roll(luma, 4, axis))-luma
            for axis in (0, 1)
        ])
        self.assertGreater((pale & (depth > 13)).mean(), .012)
        self.assertGreater(luma.mean(), 184)


if __name__ == '__main__':
    unittest.main()
