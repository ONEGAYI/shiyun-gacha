"""V28 三维分镜契约。归一化画幅从左上角起算，帧号从 0 起算。"""
from itertools import combinations
from math import pi
import unittest

import numpy as np

from tools.fold import score


class FoldTest(unittest.TestCase):
    def test_one_sheet_stacks_and_releases_without_intersection(self):
        for i in range(4):
            for f in range(score.COUNT):
                p = score.page(i, f)
                for x in (-9.8, 9.8):
                    self.assertLess(np.linalg.norm(np.subtract(
                        p.at(x, p.height), p.at(x, 0, lid=True))), 1e-6)
                if 139 <= f <= 170:
                    self.assertAlmostEqual(p.angle, pi/2)
                    self.assertAlmostEqual(p.fold, pi/2)
                if f == 0 or f == 203 or f >= 215:
                    self.assertAlmostEqual(p.angle + p.fold, 0)
                for lid in (False, True):
                    for x, y in p.outline(lid):
                        self.assertGreaterEqual(p.at(x, y, lid=lid)[2], -1e-6)

        # 纸页本体含双面描边、背纹，厚 1.6 mm；检查折合和弹开中途的相邻面。
        # 分离轴包含两面的法线、边的外法线及异面边的叉积。
        for f in range(20, 204):
            faces = []
            for i in range(4):
                p = score.page(i, f)
                for lid in (False, True):
                    xy = p.outline(lid)
                    pts = np.array([p.at(x, y, z, lid) for z in (-.08, .08) for x, y in xy])
                    normals = np.array([pts[4] - pts[0], pts[1] - pts[0], pts[2] - pts[1],
                                        pts[3] - pts[2], pts[0] - pts[3]])
                    faces.append((pts, normals))
            for (a, (pa, na)), (b, (pb, nb)) in combinations(enumerate(faces), 2):
                if np.any(pa.min(0) > pb.max(0)) or np.any(pb.min(0) > pa.max(0)):
                    continue
                axes = np.vstack((na[0], nb[0], np.cross(na[0], na[1:]), np.cross(nb[0], nb[1:]),
                                  np.cross(na[:, None, :], nb[None, :, :]).reshape(-1, 3)))
                px, py = pa @ axes.T, pb @ axes.T
                self.assertTrue(np.any(px.min(0) > py.max(0) + 1e-8) or
                                np.any(py.min(0) > px.max(0) + 1e-8), (f, a, b))

    def test_follow_moon_to_seal_then_serve_in_portrait(self):
        self.assertEqual((score.COUNT, score.FPS), (300, 30))
        for f in range(171):
            lens = score.camera(f)
            x, y = lens.project(score.moon(f).xyz)
            self.assertTrue(.12 < x < .88 and .067 < y < .72, (f, x, y))
        self.assertLess(score.camera(0).project(score.moon(0).xyz)[1], .26)
        self.assertLess(np.linalg.norm(np.subtract(score.camera(150).project(score.moon(150).xyz),
                                                 (.50, .45))), .12)
        # 真实换侧，不以绕光轴滚转代替。
        self.assertGreater(score.camera(148).eye[0] - score.camera(70).eye[0], 24)
        self.assertLess(score.camera(220).eye[0], -6)
        self.assertGreater(score.bed(164), 10)
        self.assertLess(score.bed(143), score.bed(139)-.7)
        self.assertAlmostEqual(score.bed(203), .085)
        self.assertLess(score.meal(136).size, .01)
        self.assertGreater(score.meal(173).size, .99)
        rest = score.meal(299).xyz[2]
        self.assertAlmostEqual(score.meal(203).xyz[2], rest)
        self.assertGreater(score.meal(217).xyz[2], rest+6)
        self.assertAlmostEqual(score.meal(239).xyz[2], rest)
        self.assertGreater(score.meal(242).xyz[2], rest+.15)
        self.assertEqual(score.meal(249), score.meal(299))
        for f in range(186, 300):
            lens = score.camera(f)
            x, y, z = score.meal(f).xyz
            arc = [lens.project((x+9.4*np.cos(a), y+9.4*np.sin(a), z+5))
                   for a in np.linspace(0., 2*np.pi, 33)]
            self.assertGreater(np.min(arc), .025, f)
            self.assertLess(np.max(arc), .975, f)
            if f >= 239:
                self.assertGreater(np.ptp(np.array(arc)[:, 0]), .73, f)
                self.assertTrue(.44 <= lens.project((x, y, z+4))[1] <= .63)

    def test_cues_match_press_slap_and_landing_without_clipping(self):
        from tools.fold.foley28 import track
        pcm = track()
        self.assertEqual(pcm.shape, (480000, 2))
        self.assertEqual(pcm.dtype, np.int16)
        self.assertTrue(np.all(np.abs(pcm[[0, -1]]) < 2))
        self.assertTrue(20500 < np.abs(pcm).max() < 28000)
        for f in (139, 203, 239):
            contact = pcm[(f-1)*1600:(f+2)*1600]
            self.assertGreater(np.max(np.abs(contact)), 8500, f)
        self.assertLess(np.max(np.abs(pcm[151*1600:159*1600])), 2000)
        self.assertGreater(np.std(pcm[245*1600:250*1600]), 50)
        self.assertFalse(np.array_equal(pcm[:, 0], pcm[:, 1]))
