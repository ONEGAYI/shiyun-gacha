"""西餐包的拉面、炸鸡：切面、炸衣、实际承托和上桌惯性，单位为厘米。"""
from collections import Counter
from dataclasses import replace
from math import hypot
import unittest

import numpy as np

from compact import _round_positions
from noodler import _Surface
from recipes import Recipe, dish
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID, from_kitchen, refine_tops


def _pieces(k, name):
    return [p for p in k.parts if p.name == name]


def _mobile(p):
    return p.name.split("·")[0].strip() not in RIGID


def _axes(part):
    xy = np.array(part.verts)[:, :2]
    _, axes = np.linalg.eigh(np.cov(xy.T))
    short, long = (xy @ axes).T
    return long-(long.min()+long.max())/2, short


def _cut_normal(part, mask):
    f = np.array(part.faces)
    a, b, c = np.array(part.verts)[f[mask[f].all(axis=1)]].transpose(1, 0, 2)
    normal = np.cross(b-a, c-a).sum(axis=0)
    return normal/np.linalg.norm(normal)


class RamenChicken(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ramen = dish(Recipe("ramen_chicken", "ramen", "拉面"))
        cls.chicken = dish(Recipe("ramen_chicken", "fried_chicken", "炸鸡"))

    def test_broth_stays_put_and_drifting_garnish_clears_porcelain(self):
        k = self.ramen
        bowl, = _pieces(k, "青釉 · 碗")
        r = np.ptp(bowl.verts, axis=0)[0]/2
        d = -min(z for _, _, z in bowl.verts)
        soup, = [p for p in k.parts if p.name.startswith("汤底 · ")]
        self.assertFalse(_mobile(soup))
        self.assertAlmostEqual(max(hypot(x, y) for x, y, _ in soup.verts), .922*r, delta=.05)
        self.assertLess(soup.rough, .2)
        self.assertGreater(np.median(soup.colors, axis=0)[0], 153)
        self.assertGreater(len(_pieces(k, "香油花")), 8)
        surface = _Surface()
        for p in k.parts[4:]:
            if p.name == "香油花" or p is soup:
                self.assertFalse(_mobile(p))
                continue
            self.assertTrue(_mobile(p))
            x, y, z = np.asarray(p.verts).T
            # 内壁是 64 边形，浸汤处比碗口收窄。
            self.assertGreater(z.min(), -.34*d)
            inside = (.922+.064*np.minimum(z, 0)/(.34*d))*r*np.cos(np.pi/64)
            self.assertTrue((np.hypot(x, y)+.035*r < inside).all(), p.name)
            self.assertGreater(z.max(), .05, p.name)
            if p.name == "葱花":
                gap = min(c-max(0., surface(a, b)) for a, b, c in p.verts)
                self.assertTrue(-.09 < gap < .01, gap)
            else:
                self.assertLess(z.min(), 0., p.name)
            surface.add(p)

    def test_curly_noodles_and_nori_rise_from_the_soup(self):
        strands = _pieces(self.ramen, "波浪细面")
        self.assertGreaterEqual(len(strands), 20)
        for strand in strands:
            # 沿管截面取点；只有弧度还不够，中心线应反复换向。
            rings = np.array(strand.verts).reshape(-1, 6, 3)
            centers = rings.mean(axis=1)
            radius = np.linalg.norm(rings-centers[:, None], axis=2)
            self.assertTrue(.085 < radius.min() <= radius.max() < .17)
            self.assertGreater(np.median(strand.colors, axis=0)[1], 165)
            dx, dy = np.diff(centers[:, :2], axis=0).T
            bends = np.sign(dx[1:]*dy[:-1] - dy[1:]*dx[:-1])
            self.assertGreaterEqual(np.count_nonzero(np.diff(bends)), 3)
        sheets = _pieces(self.ramen, "烤海苔")
        self.assertGreaterEqual(len(sheets), 2)
        for p in sheets:
            self.assertGreater(np.ptp(p.verts, axis=0)[2], 3.)
            self.assertLess(np.median(p.colors, axis=0).max(), 75)
        self.assertGreaterEqual(len(_pieces(self.ramen, "葱花")), 10)

    def test_chashu_and_jammy_egg_are_open_toward_the_camera(self):
        slices = _pieces(self.ramen, "卷叉烧")
        self.assertGreaterEqual(len(slices), 2)
        for p in slices:
            self.assertGreater(min(np.ptp(p.verts, axis=0)[:2]), 4.6)
            r, g, b = np.array(p.colors).T
            self.assertGreater(np.mean(g < 105), .09)  # 焦褐外圈
            fat = (g > 185) & (b > 119)
            self.assertGreater(np.mean(fat), .10)
            self.assertGreater(np.mean((r-g > 65) & (g > 110)), .16)  # 瘦肉
            self.assertLess(_cut_normal(p, fat)[1], -.1)
            # 以约一圈半的节距退卷，肥肉应比原来集中；同心圆或平涂没有这种方向性。
            xy = np.array(p.verts)[:, :2]
            x, y = (xy-xy.mean(0)).T
            radius = np.hypot(x, y)
            angle = np.arctan2(y, x)[fat]
            unwind = 3*np.pi*radius[fat]/radius.max()
            together = max(abs(np.exp(1j*(angle+sign*unwind)).mean()) for sign in (-1, 1))
            self.assertGreater(together, abs(np.exp(1j*angle).mean())+.27)
        eggs = _pieces(self.ramen, "溏心半蛋")
        self.assertEqual(len(eggs), 2)
        for p in eggs:
            xyz = np.array(p.verts)
            r, g, b = np.array(p.colors).T
            yolk = (r > 215) & (b < 70) & (g < 165)
            white = (g > 200) & (b > 154)
            self.assertTrue(2. < np.ptp(xyz[yolk, 0]) < 3.4)
            self.assertGreater(np.ptp(xyz[white, 0]), 3.5)
            self.assertGreater(xyz[yolk, 2].min(), .15)
            self.assertLess(_cut_normal(p, yolk)[1], -.1)
            self.assertGreater(np.ptp(xyz[:, 2]), 1.7)
            self.assertLess(p.rough, .32)

    def test_drumsticks_narrow_at_the_joint_and_wings_are_flatter(self):
        legs = _pieces(self.chicken, "炸鸡腿")
        wings = _pieces(self.chicken, "炸翅中")
        self.assertGreaterEqual(len(legs), 2)
        self.assertGreaterEqual(len(wings), 2)
        for p in legs:
            x, y = _axes(p)
            self.assertGreater(np.ptp(x), 10.)
            self.assertGreater(np.ptp(y), 4.5)
            ends = [np.ptp(y[(u > .35*x.max()) & (u < .78*x.max())]) for u in (x, -x)]
            self.assertGreater(max(ends), 1.65*min(ends))
            # 骨节应只从较细一端露出。
            bone = np.min(p.colors, axis=1) > 126
            self.assertTrue(bone.any())
            self.assertGreater(abs(x[bone].mean()), .85*x.max())
        for p in wings:
            x, y = _axes(p)
            self.assertTrue(6. < np.ptp(x) < 9.)
            self.assertGreater(np.ptp(y), 3.)
            plane = np.column_stack((x, y, np.ones_like(x)))
            z = np.array(p.verts)[:, 2]
            flat = z-plane @ np.linalg.lstsq(plane, z, rcond=None)[0]
            self.assertLess(np.ptp(flat), .9*np.ptp(y))

    def test_crust_has_real_flakes_and_toasted_valleys(self):
        for p in self.chicken.parts[4:]:
            r, g, b = np.array(p.colors).T
            self.assertGreater(np.median(r), 175)
            self.assertGreater(np.median(g-b), 65)
            self.assertGreater(np.ptp(np.percentile(g, [5, 95])), 66)
            self.assertGreater(p.rough, .4)
            # 色差之外，相邻三角面间也应有明显的脆棱。
            f = np.array(p.faces)
            a, b, c = np.array(p.verts)[f].transpose(1, 0, 2)
            n = np.cross(b-a, c-a)
            area = np.linalg.norm(n, axis=1)
            n /= area[:, None]
            i, j = f.ravel(), np.roll(f, 1, axis=1).ravel()
            edges = np.minimum(i, j)*len(p.verts)+np.maximum(i, j)
            order = edges.argsort()
            u, v = (order.reshape(-1, 2)//3).T
            cosine = (n[u]*n[v]).sum(axis=1)
            self.assertGreater(np.mean(cosine < .75), .18)
            # 局部起鳞，留出连片平缓的炸衣。按面积算，不让细碎脆棱的面数主导。
            turns = cosine[order.argsort()//2].reshape(-1, 3)
            self.assertGreater(area[(turns > .89).all(1)].sum()/area.sum(), .18)

    def test_served_drumsticks_have_no_row_of_sharp_teeth(self):
        # 投影到实际的两个手机机位，沿长轴看上下轮廓。跨 3.2 mm 突出 1 mm
        # 的孤峰只可零星出现，不能让每隔一小段就翘起的尖角掩盖鸡腿收腰。
        for p in _pieces(self.chicken, "炸鸡腿"):
            x, y, z = np.array(p.verts).T
            sx = (x+.11*y)/hypot(1, .11)
            f = np.array(p.faces)
            i, j = f.ravel(), np.roll(f, 1, axis=1).ravel()
            right = sx[i] < sx[j]
            a, b = i[right], j[right]
            for tilt in np.radians([39, 26]):
                sy = (y-.11*x)*np.sin(tilt)/hypot(1, .11)+z*np.cos(tilt)
                bounds = []
                for column in np.arange(sx.min()+.55, sx.max()-.55, .04):
                    hit = (sx[a] <= column) & (sx[b] >= column)
                    u, v = a[hit], b[hit]
                    t = (column-sx[u])/(sx[v]-sx[u])
                    heights = sy[u]+t*(sy[v]-sy[u])
                    bounds.append((heights.min(), -heights.max()))
                for line in np.array(bounds).T:
                    middle = line[4:-4]
                    spike = np.minimum(line[8:], line[:-8])-middle
                    peaks = (line[3:-5] > middle) & (line[5:-3] > middle)
                    self.assertLessEqual(np.count_nonzero(peaks & (spike > .10)), 3)
                    deviation = abs(middle-.5*(line[8:]+line[:-8]))
                    self.assertLess(np.percentile(deviation, 95), .11)

    def test_fried_pieces_rest_on_plate_and_one_another(self):
        china, = _pieces(self.chicken, "青釉 · 碟")
        r = np.ptp(china.verts, axis=0)[0]/2
        surface = _Surface()
        stacked = 0
        for p in self.chicken.parts[4:]:
            self.assertTrue(_mobile(p))
            x, y, z = np.array(p.verts).T
            self.assertGreaterEqual(z.min(), 0.)
            lip = r*np.interp(z, [0., .144, .475, .93, 1.24], [.78, .824, .88, .93, .965])
            self.assertTrue((np.hypot(x, y)+.035*r < lip*np.cos(np.pi/64)).all(), p.name)
            gaps = np.array([c-max(0., surface(a, b)) for a, b, c in p.verts])
            self.assertTrue(-.12 < gaps.min() < .01, gaps.min())
            # 不能让整只鸡腿仅在一片炸衣的尖端保持平衡。
            feet = np.array(p.verts)[gaps < .12, :2]
            self.assertGreater(np.linalg.norm(np.ptp(feet, axis=0)), 2.)
            stacked += int(z.min() > .5)
            surface.add(p)
        self.assertGreater(stacked, 0)
        self.assertGreater(surface(0, 0), 2.)

    def test_closed_solids_do_not_pierce_themselves_even_at_l3(self):
        for k in (self.ramen, self.chicken):
            v, f = refine_tops(*from_kitchen(k))
            xyz = v[:, :3].astype("<f4").astype(float)
            _round_positions(xyz, f, 8192)
            xyz *= np.ptp(k.parts[0].verts, axis=0)[0]
            offset = 0
            for index, p in enumerate(k.parts):
                size = len(p.verts) if p.smooth else 3*len(p.faces)
                if _mobile(p):
                    with self.subTest(part=p.name, index=index):
                        edges = Counter((a, b) for tri in p.faces for a, b in zip(tri, tri[1:]+tri[:1]))
                        self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()))
                        self.assertFalse(_pierced(p))
                        rounded = replace(p, verts=xyz[offset:offset+size])
                        self.assertFalse(_pierced(rounded))
                offset += size


if __name__ == "__main__":
    unittest.main()
