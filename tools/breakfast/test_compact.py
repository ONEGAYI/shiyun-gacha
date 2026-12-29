"""手机食器压缩的独立几何夹具，不需要 Blender 或已烘焙的模型。"""
import unittest
import zlib

import numpy as np

from compact import compact
from tray_mesh import pack


def sheet(n=16):
    # 底盘和一片平面食材。片边界不与底盘共点，格距为盘径的 1/128。
    i, j = np.indices((n, n)).reshape(2, -1)
    v = np.zeros((n*n+4, 14))
    v[:4, :3] = [(-.5, 0, -.5), (-.5, 0, .5), (.5, 0, .5), (.5, 0, -.5)]
    v[4:, 0] = (i-n/2)/128
    v[4:, 1] = .125
    v[4:, 2] = (j-n/2)/128
    v[4:, 11] = 1.
    v[:, 4] = 1.
    v[:, 6:11] = .731, .246, .155, .30, .834
    v[:, 12:] = -1.
    a = np.arange(4, len(v)).reshape(n, n)[:-1, :-1].ravel()
    f = np.vstack(([0, 1, 2], [0, 2, 3],
                   np.column_stack([a, a+1, a+n+1]), np.column_stack([a, a+n+1, a+n])))
    return v, f


class CompactTest(unittest.TestCase):
    def test_short_same_tint_edge_must_not_erase_a_thin_highlight(self):
        v, f = sheet(4)
        # 两个亮点完全同色，但收缩后另一个亮点会与深色邻点插值，亮线变成亮点。
        v[9:11, 6:9] = 1.
        for level in (1, 2, 3):
            new, _ = compact(v, f, level=level)
            self.assertEqual(np.count_nonzero(new[:, 6] == 1.), 2)

    def test_third_level_reduces_irregular_but_flat_closed_fans(self):
        v, f = sheet(4)
        # 翻过中心格的对角线。仅有的四个内点分别有 5、7、7、5 个邻点。
        f[6], f[15] = [9, 10, 13], [10, 14, 13]
        new, faces = compact(v, f, level=3)
        self.assertLess(len(new), len(v))
        self.assertEqual(len(f)-len(faces), 2*(len(v)-len(new)))

    def test_nearly_flat_fold_with_smooth_vertex_normals_keeps_its_lip(self):
        v, f = sheet(10)
        # 夹馅边缘的上下两片几乎平行且朝向相反。折口处顶点法线虽相近，
        # 却横在两个面法线之间，仅测新点到旧平面的距离会误收缩。
        v[4:, 1] += v[4:, 0]/16
        v[4:, 0] = np.abs(v[4:, 0])
        v[4:, 3:6] = (1., 0., 0.)
        new, _ = compact(v, f, level=3)
        np.testing.assert_array_equal(new[new[:, 0] == 0., :3], v[v[:, 0] == 0., :3])

    def test_third_level_combines_flat_shadow_samples_within_original_edge_limit(self):
        v, f = sheet()
        v[4:, 11] = 0.
        v[4:, 0] *= 3
        v[4:, 2] *= 2
        _, moderate = compact(v, f, level=2)
        new, faces = compact(v, f, level=3)
        self.assertLess(len(faces), len(moderate))
        top = faces[new[faces[:, 0], 1] > 0.]
        vertices = new[top, :3]
        self.assertLessEqual(np.linalg.norm(vertices - np.roll(vertices, 1, axis=1), axis=2).max(), .045)

    def test_close_layers_do_not_snap_to_the_same_surface(self):
        # 杯上的双色细线各自都能保持面积，但量化后也不能相互贴在一起。
        v, f = sheet(3)
        base = v[4:].copy()
        v = np.vstack([v, base, base])
        v[4:13, 1] += .00002
        v[13:22, 1] += .00001
        v[13:22, 9] = .24
        v[22:, 1] += .025
        f = np.vstack([f, f[2:]+9, f[2:]+18])
        for level in (1, 2, 3):
            new, _ = compact(v, f, level=level)
            self.assertTrue((new[4:13, 1] > new[13:22, 1]).all())

    def test_shadow_receivers_named_skins_and_material_edges_keep_their_samples(self):
        for name in ("承影面", "荷叶薄皮", "粗糙度交界", "UV 接缝"):
            with self.subTest(name=name):
                v, f = sheet()
                if name == "承影面":
                    v[4:, 11] = 0.
                elif name == "荷叶薄皮":
                    v[4:, 13] = 1.
                elif name == "粗糙度交界":
                    v[4::2, 9] = .45
                else:
                    v[:4, 12:] = (.33, .64)
                for level in ((1, 2) if name == "承影面" else (1, 2, 3)):
                    new, faces = compact(v, f, level=level)
                    np.testing.assert_array_equal(faces, f)
                    np.testing.assert_array_equal(new[:, [9, 11, 12, 13]], v[:, [9, 11, 12, 13]])

    def test_smooth_interior_loses_faces_but_not_the_boundary_or_winding(self):
        v, f = sheet()

        def boundary(p, triangles):
            pairs = np.column_stack((triangles.ravel(), np.roll(triangles, 1, axis=1).ravel()))
            edges, count = np.unique(np.sort(pairs, axis=1), axis=0, return_counts=True)
            self.assertLessEqual(count.max(), 2)
            return p[edges[count == 1], :3]

        for level in (1, 2, 3):
            new, faces = compact(v, f, level=level)
            self.assertLess(len(new), len(v))
            self.assertEqual(len(f)-len(faces), 2*(len(v)-len(new)))
            np.testing.assert_array_equal(np.unique(faces), np.arange(len(new)))
            np.testing.assert_array_equal(boundary(new, faces), boundary(v, f))
            a, b, c = new[faces, :3].transpose(1, 0, 2)
            self.assertTrue((np.cross(b-a, c-a)[:, 1] > 0).all())
            self.assertTrue((np.ptp(new[faces, 11], axis=1) == 0).all())
            self.assertEqual(pack(new, faces), pack(*compact(v, f, level=level)))
            _, textured = compact(v, f, textured=True, level=level)
            np.testing.assert_array_equal(textured, f)

    def test_rounding_protects_thin_faces_split_seams_extents_and_feet(self):
        v, f = sheet(4)
        v[4:, :3] += .000027
        # 同一个位置有两个 UV。薄褶的一边短于量化步长，整片取整会把它压扁。
        v = np.vstack([v, v[[4, 4, 5]]])
        v[-2, 0] += 1e-6
        v[-1, 1] = .000011
        v[-3:, 12:] = (.3, .6)
        f = np.vstack([f, [len(v)-3, len(v)-2, len(v)-1]])

        def areas(p):
            a, b, c = p[f, :3].astype('<f4').astype(float).transpose(1, 0, 2)
            return np.cross(b-a, c-a)

        for level in (1, 2, 3):
            new, faces = compact(v, f, textured=True, level=level)
            np.testing.assert_array_equal(faces, f)
            p = new[:, :3]
            self.assertTrue(np.any(p != v[:, :3]))
            self.assertLessEqual(np.abs(p-v[:, :3]).max(), min(level, 2)/32768)
            np.testing.assert_array_equal(p.min(axis=0), v[:, :3].min(axis=0))
            np.testing.assert_array_equal(p.max(axis=0), v[:, :3].max(axis=0))
            np.testing.assert_array_equal(p[:4], v[:4, :3])
            np.testing.assert_array_equal(p[4], p[-3])
            self.assertGreater(p[-1, 1], .00001)
            self.assertTrue(((areas(v)*areas(new)).sum(axis=1) > 0).all())

    def test_unknown_level_is_rejected(self):
        for level in (0, 4):
            with self.assertRaises(ValueError):
                compact(*sheet(), level=level)

    def test_mixed_textured_dish_keeps_slots_and_weights_while_reducing_deflate_size(self):
        v, f = sheet()
        v[:4, 12:] = [(0., .1234), (0., .9876), (1., .9876), (1., .1234)]
        t = np.linspace(0., 1., len(v))
        v[:, 3:6] = np.column_stack([np.cos(t), np.sin(t), 0*t])
        v[:, 6:9] += .08*t[:, None]
        v[:, 10] -= .13*t
        v.setflags(write=False)
        f.setflags(write=False)
        size = len(zlib.compress(pack(v, f)))
        for level in (1, 2, 3):
            new, faces = compact(v, f, textured=True, level=level)
            np.testing.assert_array_equal(faces, f)
            np.testing.assert_array_equal(new[:, [9, 11, 12, 13]], v[:, [9, 11, 12, 13]])
            np.testing.assert_allclose(new[:, 6:11], v[:, 6:11], atol=min(level, 2)/512)
            np.testing.assert_allclose(np.linalg.norm(new[:, 3:6], axis=1), 1., atol=1e-6)
            np.testing.assert_allclose(new[:, 3:6], v[:, 3:6], atol=min(level, 2)/300)
            self.assertLess(len(zlib.compress(pack(new, faces))), size)
            self.assertFalse(np.shares_memory(v, new) or np.shares_memory(f, faces))


if __name__ == "__main__":
    unittest.main()
