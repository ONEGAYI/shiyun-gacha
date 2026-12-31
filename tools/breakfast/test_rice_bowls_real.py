"""四份米饭的实模契约。直接量成品三角面，单位为厘米。"""
from collections import defaultdict
from math import floor
import unittest

import numpy as np

from compact import compact
from kitchen import Kitchen
from rice_bowls import egg_fried_rice, sausage_fried_rice, steamed_rice, yangzhou_fried_rice
from tray_mesh import RIGID, from_kitchen, refine_tops


def _surface(part):
    """按投影建小格，在实际饭面上竖直切一刀，不用配方的理想弧线。"""
    cells = defaultdict(list)
    for i, j, k in part.faces:
        x, y, z = part.verts[i]
        a, b, c = part.verts[j]
        d, e, f = part.verts[k]
        area = (a-x)*(e-y)-(d-x)*(b-y)
        if area <= 1e-10:
            continue
        for u in range(floor(min(x, a, d)), floor(max(x, a, d))+1):
            for v in range(floor(min(y, b, e)), floor(max(y, b, e))+1):
                cells[u, v].append((x, y, z, a-x, b-y, c-z, d-x, e-y, f-z, area))

    def height(px, py):
        for x, y, z, a, b, c, d, e, f, area in cells[floor(px), floor(py)]:
            u = ((px-x)*e-(py-y)*d)/area
            v = (a*(py-y)-b*(px-x))/area
            if min(u, v, 1-u-v) >= -1e-7:
                return z+c*u+f*v
        return -np.inf
    return height


def _axes(part):
    pts = np.array(part.verts)
    _, basis = np.linalg.eigh(np.cov(pts.T))
    return (pts-pts.mean(0)) @ basis


class RiceBowls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.food, cls.china, cls.trays = {}, {}, {}
        for cook in (egg_fried_rice, yangzhou_fried_rice, sausage_fried_rice, steamed_rice):
            k = Kitchen()
            cook(k)
            k.validate()
            cls.trays[cook] = k
            cls.china[cook], = (p for p in k.parts if p.name.startswith("青釉 · "))
            cls.food[cook] = defaultdict(list)
            for p in k.parts:
                if p.name.split("·")[0].strip() not in RIGID:
                    cls.food[cook][p.name].append(p)

    def test_mass_sits_on_the_china_and_clears_the_rim_during_settle(self):
        for cook, parts in self.food.items():
            with self.subTest(dish=cook.__name__):
                china = self.china[cook]
                x, _, z = np.array(china.verts).T
                # 沿 +X 从碟心/碗底读到最高口沿；取正多边形内切圆作保守边界。
                meridian = [(a, c) for a, b, c in reversed(china.verts) if a >= 0 and b == 0]
                radius, height = np.array(meridian[:np.argmax([h for _, h in meridian])+1]).T
                xyz = np.vstack([p.verts for group in parts.values() for p in group])
                r = np.linalg.norm(xyz[:, :2], axis=1)
                # 全方向都多让出落桌惯性的最大合位移，包含左右两次换菜。
                edge = (r+np.hypot(.014, .0105)*np.ptp(x))/np.cos(np.pi/64)
                self.assertLess(max(edge), max(radius))
                self.assertGreaterEqual(min(xyz[:, 2]-np.interp(edge, radius, height)), -1e-6)
                bed = np.array(parts["饭心"][0].verts)
                foot = bed[bed[:, 2] < height[0]+.02]
                self.assertGreater(np.ptp(foot, axis=0)[:2].min(), 1.)
                self.assertGreater(max(bed[:, 2])-max(z), 1.3)

    def test_packed_flat_bottom_clears_the_plate_when_centres_slide_apart(self):
        # 同格重合的两个中心点不会取整，其余平底取整后可能反比中心高。
        for cook in (yangzhou_fried_rice, sausage_fried_rice):
            with self.subTest(dish=cook.__name__):
                v, f = refine_tops(*from_kitchen(self.trays[cook]))
                points, _ = compact(v.astype("<f4").astype(float), f, level=3)
                r = np.hypot(points[:, 0], points[:, 2])
                moving = points[:, 11] == 1
                self.assertLess(max(r[moving])+np.hypot(.014, .0105), .38)
                well = points[~moving & (r < .38), 1]
                self.assertAlmostEqual(min(points[moving, 1]), max(well), places=6)

    def test_grains_and_toppings_straddle_the_actual_surface(self):
        for cook, parts in self.food.items():
            top = _surface(parts["饭心"][0])
            for name, items in parts.items():
                if name == "饭心":
                    continue
                with self.subTest(dish=cook.__name__, part=name):
                    for p in items:
                        gaps = [z-top(x, y) for x, y, z in p.verts]
                        self.assertLess(min(gaps), 0., f"{name} 悬空")
                        self.assertGreater(max(gaps), .015, f"{name} 整块埋住")

    def test_swollen_grains_are_longer_than_wide_and_not_balls(self):
        for cook, parts in self.food.items():
            with self.subTest(dish=cook.__name__):
                grains = parts["米粒"]
                self.assertGreater(len(grains), 460)
                h, w, length = np.median([np.ptp(_axes(p), axis=0) for p in grains], axis=0)
                self.assertTrue(.48 < length < .83)
                self.assertGreater(length/w, 1.65)
                self.assertGreater(length/h, 2.)
                self.assertLess(max(p.rough for p in grains), .4)

    def test_short_thin_grains_show_only_a_low_crown_above_soft_clumps(self):
        for cook, parts in self.food.items():
            with self.subTest(dish=cook.__name__):
                bed = parts["饭心"][0]
                top = _surface(bed)
                radius = np.ptp(np.array(bed.verts)[:, 0])/2
                grains = parts["米粒"]
                # 用饭堆中部量露出高度，避开陡肩处斜切放大的误差。
                exposed = [max(z-top(x, y) for x, y, z in p.verts)
                           for p in grains if np.hypot(*np.mean(p.verts, axis=0)[:2]) < .75*radius]
                self.assertGreater(len(exposed), 160)
                self.assertLess(np.median(exposed), .064)
                self.assertLess(np.quantile(exposed, .9), .095)
                h, w, length = np.median([np.ptp(_axes(p), axis=0) for p in grains], axis=0)
                self.assertTrue(h < .135 and w < .252 and length < .565)
                # 不能靠把米全部埋平过关。饭心同一圈仍有软团起伏。
                heights = [top(.62*radius*np.cos(a), .62*radius*np.sin(a))
                           for a in np.linspace(0, 2*np.pi, 96, endpoint=False)]
                self.assertGreater(np.ptp(np.quantile(heights, [.1, .9])), .18)

    def test_shoulders_have_fine_rice_relief_between_the_loose_grains(self):
        # 在没叠独立卧粒的饭心上量，相隔 1.6 毫米的三点不应近似一条直线。
        for cook, parts in self.food.items():
            with self.subTest(dish=cook.__name__):
                bed = parts["饭心"][0]
                top = _surface(bed)
                changes = []
                for r in np.ptp(np.array(bed.verts)[:, 0])/2 * np.array([.74, .81, .88]):
                    angles = np.linspace(0, 2*np.pi, round(2*np.pi*r/.16), endpoint=False)
                    heights = np.array([top(r*np.cos(a), r*np.sin(a)) for a in angles])
                    changes.extend(abs(np.roll(heights, 1)+np.roll(heights, -1)-2*heights))
                self.assertTrue(.025 < np.median(changes) < .085, cook.__name__)

    def test_steamed_rice_has_ivory_clumps_above_a_deep_bowl(self):
        parts = self.food[steamed_rice]
        self.assertEqual(set(parts), {"米粒", "饭心"})
        self.assertLess(np.min(self.china[steamed_rice].verts, axis=0)[2], -4.)
        grains = parts["米粒"]
        rgb = np.vstack([p.colors for p in grains])
        self.assertGreater(np.median(rgb[:, 2]), 218)
        self.assertLess(np.median(rgb[:, 0]-rgb[:, 2]), 28)
        xyz = np.array([np.mean(p.verts, axis=0) for p in grains])
        band = xyz[abs(np.hypot(*xyz[:, :2].T)-3.6) < .18, 2]
        self.assertGreater(np.ptp(np.quantile(band, [.1, .9])), .14)

    def test_scrambled_egg_is_torn_into_uneven_gold_curds_with_hollow_scallions(self):
        parts = self.food[egg_fried_rice]
        eggs, onions = parts["炒蛋"], parts["葱花"]
        self.assertGreater(len(eggs), 14)
        lengths = [np.ptp(_axes(p)[:, -1]) for p in eggs]
        self.assertGreater(max(lengths), 1.6*min(lengths))
        r, g, b = np.median(np.vstack([p.colors for p in eggs]), axis=0)
        self.assertTrue(r > 222 and g > 146 and b < 95)
        self.assertGreater(len(onions), 6)
        for p in onions:
            self.assertGreater(min(np.linalg.norm(_axes(p)[:, 1:], axis=1)), .065)

    def test_yangzhou_has_curled_prawns_ham_dice_and_green_peas(self):
        parts = self.food[yangzhou_fried_rice]
        self.assertGreaterEqual(len(parts["虾仁"]), 3)
        for p in parts["虾仁"]:
            cross = _axes(p)[:, 1:]
            self.assertGreater(np.ptp(cross, axis=0).min(), 1.6)
            # 两条主轴张开的背弧，留有朝一边敞开的虾腹。
            self.assertGreater(min(np.linalg.norm(cross, axis=1)), .10)
            self.assertGreater(np.ptp(np.array(p.colors)[:, 1]), 65)
        self.assertGreater(len(parts["火腿丁"]), 7)
        for p in parts["火腿丁"]:
            span = np.ptp(_axes(p), axis=0)
            self.assertTrue(.29 < min(span) and max(span) < 1.)
            r, g, _ = np.median(p.colors, axis=0)
            self.assertGreater(r-g, 50)
        self.assertGreater(len(parts["青豆"]), 7)
        for p in parts["青豆"]:
            r, g, b = np.median(p.colors, axis=0)
            self.assertGreater(g, max(r, b))

    def test_sausage_slices_have_dark_casings_and_pale_fat_in_the_cut(self):
        slices = self.food[sausage_fried_rice]["腊肠片"]
        self.assertGreaterEqual(len(slices), 7)
        # 顶部也能看到腊肠，不能只沿底边围一圈。
        centers = np.array([np.mean(p.verts, axis=0) for p in slices])
        self.assertGreaterEqual(np.count_nonzero(np.hypot(*centers[:, :2].T) < 2.65), 2)
        self.assertGreater(np.ptp(centers[:, 2]), 2.)
        for p in slices:
            h, w, long = np.ptp(_axes(p), axis=0)
            self.assertTrue(1. < w <= long < 2.4)
            self.assertLess(h, .36*w)
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.count_nonzero((r < 156) & (g < 65)), 5)
            self.assertGreater(np.count_nonzero((r > 220) & (g > 150) & (b > 95)), 2)
            self.assertLess(p.rough, .32)


if __name__ == "__main__":
    unittest.main()
