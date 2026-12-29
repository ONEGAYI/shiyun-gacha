"""用实际原画检查交给 SparrowRig 的几何，独立审片不依赖手机资产。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import struct
import unittest
from zipfile import ZipFile

import cv2 as cv
import numpy as np

import lens
import mobile


def unpack(data):
    """按手机读到的格式拆包，保留同一帧中多次使用的原画层和绘制顺序。"""
    magic, frames, pieces = struct.unpack_from('<4sHH', data)
    if magic != b'SG26' or frames != 300:
        raise ValueError('bad header')
    at = 8
    names = []
    for _ in range(pieces):
        size = data[at]
        names.append(data[at+1:at+1+size].decode('ascii'))
        at += 1+size
    blocks = []

    def block(size, shared):
        nonlocal at
        if shared:
            index, = struct.unpack_from('<H', data, at)
            at += 2
            return blocks[index]
        blocks.append(at)
        at += size
        return blocks[-1]

    track = []
    for _ in range(frames):
        count, = struct.unpack_from('<H', data, at)
        at += 2
        stack = []
        for _ in range(count):
            part, alpha, flags, cols, rows, clip = struct.unpack_from('6B', data, at)
            matrix = np.frombuffer(data, '<f4', 9, at+6).reshape(3, 3)
            at += 42
            xy = light = None
            if cols:
                n = (cols+1)*(rows+1)
                xy = np.frombuffer(data, '<i2', 2*n, block(4*n, flags & 32)).reshape(rows+1, cols+1, 2) / 8.
                if flags & 2:
                    light = np.frombuffer(data, 'u1', n, block(n, flags & 64)).reshape(rows+1, cols+1)
            outline = np.frombuffer(data, '<i2', 2*clip, at).reshape(-1, 2) / 8.
            at += 4*clip
            stack.append((names[part], matrix, alpha, flags & 31, xy, light, outline))
        track.append(stack)
    if at != len(data):
        raise ValueError('trailing data')
    return names, track


class LiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import live
        build = Path(__file__).resolve().parents[2] / 'build/dawn'
        build.mkdir(parents=True, exist_ok=True)
        tmp = TemporaryDirectory(dir=build)
        cls.addClassCleanup(tmp.cleanup)
        cls.out = Path(tmp.name) / '晨窗 美术'
        archive = Path(tmp.name) / '晨窗.zip'
        live.archive(archive)
        with ZipFile(archive) as bundle:
            bundle.extractall(cls.out)
        cls.names, cls.track = unpack((cls.out / 'rig.bin').read_bytes())
        cls.rail = np.fromfile(cls.out / 'rail.bin', '<f4').reshape(300, 6)

    def test_only_reusable_parts_and_camera(self):
        np.testing.assert_array_equal(self.rail, mobile.rail())
        art = {p.relative_to(self.out).as_posix() for p in self.out.rglob('*') if p.is_file()}
        self.assertEqual(art, {'rail.bin', 'rig.bin', *(f'parts/{name}.webp' for name in self.names)})
        self.assertLessEqual(len(self.names), 48)
        self.assertLess(sum((self.out / p).stat().st_size for p in art), 7*1024**2)
        for name in self.names:
            bitmap = cv.imdecode(np.fromfile(self.out / 'parts' / (name+'.webp'), np.uint8), -1)
            self.assertGreater(bitmap.std(), 2, name)
            self.assertGreater(sum(any(row[0] == name for row in layers)
                                   for layers in self.track), 1, name)
        for f, layers in enumerate(self.track):
            self.assertTrue(layers, f)
            self.assertTrue(all(np.isfinite(row[1]).all() for row in layers), f)

    def part(self, f, name):
        return next(layer for layer in self.track[f] if layer[0] == name)

    def test_fixed_planes_keep_visible_pixels_but_not_offscreen_borders(self):
        import paint_garden as garden
        import painted
        art, _ = painted.read_art(painted.ROOT, with_plate=False)
        _, _, _, lip, under, *_ = garden.pieces(art)
        for name, original, plane in (
            ('lip', lip, ((-44,-16,0), (44,-16,0), (-44,-16,-4))),
            ('under', under, ((-44,-16,-4), (44,-16,-4), (-44,-10,-4))),
        ):
            _, webp = cv.imencode('.webp', original, [cv.IMWRITE_WEBP_QUALITY, 97])
            full = cv.imdecode(webp, -1)
            crop = cv.imdecode(np.fromfile(self.out/'parts'/(name+'.webp'), np.uint8), -1)
            self.assertLess(crop.shape[1], 1600, name)
            self.assertEqual(crop.shape[0], full.shape[0])
            # 用原始投影反解裁切位置。每个被删条带都必须完全处于画幅之外。
            for f, layers in enumerate(self.track):
                if not any(row[0] == name for row in layers):
                    continue
                a, b, c = garden.projection(f/30, *plane)
                base = np.column_stack((b-a, c-a, a)) / a[2]
                change = np.linalg.solve(base, self.part(f, name)[1])
                width = full.shape[1]
                left = round(change[0,2]*width)
                right = left + crop.shape[1]
                expected = [[crop.shape[1]/width,0,left/width], [0,1,0], [0,0,1]]
                np.testing.assert_allclose(self.part(f, name)[1], base @ expected, rtol=1e-6, atol=1e-4)
                np.testing.assert_array_equal(crop, full[:, left:right])
                for x0, x1 in ((0, left+2), (right-2, width)):
                    rect = np.float64([[x0/width,0,1],[x1/width,0,1],[x1/width,1,1],[x0/width,1,1]])
                    xy = rect @ base.T
                    polygon = (xy[:,:2] / xy[:,2:]).astype('f')
                    screen = np.float32([[0,0],[720,0],[720,1280],[0,1280]])
                    self.assertEqual(cv.intersectConvexConvex(polygon, screen)[0], 0, (name, f))

    def test_reused_geometry_keeps_each_frames_lighting(self):
        import paint_garden as garden
        # 频繁重复的石面格点和帘前帘后经纬不必随每次绘制常驻。
        self.assertLess((self.out / 'rig.bin').stat().st_size, 2304 * 1024)
        stone = np.stack(np.meshgrid(np.arange(65)*16, np.arange(17)*64), -1)
        for f, layers in enumerate(self.track):
            for name, _, _, _, grid, light, _ in layers:
                if name == 'stone':
                    expected = garden.wet_light(65, 17, lens.opening(f/30))
                    np.testing.assert_array_equal(grid, stone)
                    np.testing.assert_array_equal(light, np.rint(expected*255))

    def test_peck_flip_hold_and_peek(self):
        for f, expected in ((52,(523,537)), (62,(534,547))):
            # A 图尖喙为头部裁片宽度的 97.4%、高度的 19.3%。
            tip = self.part(f, 'perch_head')[1] @ (.974,.193,1.)
            np.testing.assert_allclose(tip[:2], expected, atol=1.)
        for f in (92,93):
            names = [row[0] for row in self.track[f]]
            self.assertNotIn('perch_wing', names)
            self.assertGreater(names.index('hang_left'), names.index('hang_chest'))
        for f in (93,116,128,181,184,190,195):
            # 钩爪的裁片中心略低于趾根。回场近爪先搭沿，远爪到 F184 才落定。
            near = 0 if f < 181 else -7.22
            contact = np.array(lens.project(f/30,(near,-16,0)))*(720,1280)
            hook = self.part(f,'hang_hook')[1] @ (.5,.5,1)
            self.assertLess(np.linalg.norm(hook[:2]-contact),18,f)
            if f >= 181:
                far = np.array(lens.project(f/30,(-4.58,-16,0)))*(720,1280)
                toe = self.part(f,'toes')[1] @ (.5,.5,1)
                if f == 181:
                    self.assertGreater(np.linalg.norm(toe[:2]-far),20)
                else:
                    self.assertLess(np.linalg.norm(toe[:2]-far),4,f)
        for f, name in ((27,'perch_head_lid'), (125,'hang_head_lid'), (185,'perch_head_lid')):
            grid = self.part(f,name)[4]
            # 原图中央四分之一高约 26 px；闭眼后只剩一线，左右不拉动面颊。
            self.assertGreater(grid[25,0,1]-grid[15,0,1],24,f)
            self.assertLess(grid[25,12,1]-grid[15,12,1],4,f)

    def test_single_moving_veil_fills_the_lens_then_tracks_the_real_plate(self):
        for f in (176,181,184,188):
            back, front = [r for r in self.track[f] if r[0]=='veil']
            self.assertFalse(back[6].size)
            self.assertGreater(front[6].size,0)
            np.testing.assert_array_equal(back[4], front[4])
        xs = np.arange(721)
        last = None
        for f in range(201,300):
            names = [r[0] for r in self.track[f]]
            if f < 214:
                self.assertEqual(names,['veil'])
            else:
                self.assertEqual(names[0],'room')
                self.assertLessEqual(set(names), {'room','veil','shaft','silhouette'})
                # 静物的透视中心和推进倍率随同一行盘心、盘径缩放。
                matrix = self.track[f][0][1]
                center = matrix @ ((360+88)/896,(702.883+192)/1616,1)
                np.testing.assert_allclose(center[:2],self.rail[f,:2]*(720,1280),atol=.001)
                self.assertAlmostEqual(matrix[0,0]/896,self.rail[f,2]*720/646.33,places=5)
                self.assertAlmostEqual(matrix[0,0]/896,matrix[1,1]/1616,places=5)
            if f >= 238:
                self.assertNotIn('veil',names)
                continue
            _, _, _, flags, grid, light, _ = self.part(f,'veil')
            self.assertEqual(bool(flags & 4),f >= 214)
            self.assertGreater(light.min(),120)
            self.assertLessEqual(grid[:,0,0].max(),0)
            self.assertGreaterEqual(grid[:,-1,0].min(),720)
            self.assertTrue(np.all(np.diff(grid[0,:,0])>0))
            bottom = np.interp(xs, grid[0,:,0], grid[0,:,1])
            if f < 214:
                self.assertGreater(bottom.min(),1280)
                self.assertLess(np.interp(xs,grid[-1,:,0],grid[-1,:,1]).max(),0)
                if last is not None:
                    self.assertGreater(np.abs(grid-last).mean(),1,f)
                last = grid
            else:
                u = xs/720-.5
                mid, slope, bend = self.rail[f,3:]
                target = 1280*(mid+slope*u+bend*np.sin(2*np.pi*u))
                np.testing.assert_allclose(bottom, target, atol=.35, err_msg=f'F{f}')
        self.assertIn('silhouette',names)
        self.assertFalse(np.array_equal(self.part(265,'silhouette')[4], self.part(279,'silhouette')[4]))


if __name__ == '__main__':
    unittest.main()
