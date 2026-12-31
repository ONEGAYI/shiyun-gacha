"""在成盘三角面上量刀工、挂汁和承托。尺寸单位为厘米。"""
from collections import Counter
from math import hypot
import unittest

import numpy as np

from garden_wok import mapo_tofu, minced_pork_eggplant, sour_spicy_potato
from kitchen import Kitchen
from noodler import _Surface


def _volume(part):
    a, b, c = np.asarray(part.verts)[part.faces].transpose(1, 0, 2)
    return (a * np.cross(b, c)).sum()/6


def _lengthwise(part):
    xy = np.asarray(part.verts)[:, :2]
    _, axes = np.linalg.eigh(np.cov(xy.T))
    return (xy-xy.mean(0)) @ axes[:, 1]


def _overhead(parts):
    # 朝上的三角面在碟面的投影；各自投影之和给出能遮住豆腐的面积上限。
    area = 0.
    for p in parts:
        a, b, c = np.asarray(p.verts)[p.faces].transpose(1, 0, 2)
        area += np.maximum(0., np.cross(b-a, c-a)[:, 2]).sum()/2
    return area


class GardenWok(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plates = {}
        porcelain = Kitchen()
        porcelain.plate()
        cls.utensil = len(porcelain.parts)
        for build in (mapo_tofu, minced_pork_eggplant, sour_spicy_potato):
            k = Kitchen()
            build(k)
            k.validate()
            cls.plates[build] = k

    def test_every_cut_is_closed_and_supported(self):
        for build, k in self.plates.items():
            with self.subTest(dish=build.__name__):
                top, pool = _Surface(), _Surface()
                scale = 2*max(x for x, _, _ in k.parts[0].verts)/hypot(1., .11)
                shifts = [(0., 0.)] + [((a-.11*.0105)*scale, (.11*a+.0105)*scale)
                                        for a in (-.014, .014)]
                for p in k.parts[self.utensil:]:
                    if p.name.startswith("酱汁底 · "):
                        self.assertAlmostEqual(min(z for _, _, z in p.verts), 0.)
                        pool.add(p)
                        continue
                    edges = Counter((a, b) for f in p.faces for a, b in zip(f, f[1:]+f[:1]))
                    self.assertTrue(all(n == edges[b, a] == 1 for (a, b), n in edges.items()), p.name)
                    # 汁滩留在碟心，错开固体再看最低接触点，不能只在静止时贴盘。
                    bases = [(x, y, z, max(0., top(x, y))) for x, y, z in p.verts]
                    for dx, dy in shifts:
                        gap = min(z-max(h, pool(x+dx, y+dy)) for x, y, z, h in bases)
                        self.assertTrue(-.09 <= gap <= .02, (p.name, gap))
                    top.add(p)

    def test_plate_lands_without_food_cutting_through_the_lip(self):
        for build, k in self.plates.items():
            with self.subTest(dish=build.__name__):
                plate = next(p for p in k.parts if p.name == "青釉 · 碟")
                r = max(x for x, _, _ in plate.verts)
                profile = sorted((x, z) for x, y, z in plate.verts
                                 if abs(y) < 1e-6 and 0 <= x < .98*r and z >= 0)
                radius, height = np.asarray(profile).T
                # 最大落定偏移的模长，按任意方向给所有固体留出空间。
                for p in k.parts[self.utensil:]:
                    x, y, z = np.asarray(p.verts).T
                    reach = np.hypot(x, y)
                    if not p.name.startswith("酱汁底 · "):
                        reach += 2*r*hypot(.014, .0105)
                    self.assertLess(reach.max(), radius[-1])
                    self.assertTrue((z >= np.interp(reach, radius*np.cos(np.pi/64), height)-1e-6).all(), p.name)

    def test_mince_forms_a_shallow_layer_not_towers(self):
        for build, meat, limit in ((mapo_tofu, "牛肉末", .54), (minced_pork_eggplant, "猪肉末", .7)):
            with self.subTest(dish=build.__name__):
                base = _Surface()
                pieces = []
                for p in self.plates[build].parts[self.utensil:]:
                    if p.name in ("嫩豆腐", "带皮茄条") or p.name.startswith("酱汁底"):
                        base.add(p)
                    if p.name == meat:
                        # 只从豆腐、茄条和酱汁量起；不能把前一粒肉末当成新的基准。
                        beneath = max(base(x, y) for x, y, _ in p.verts)
                        pieces.append(max(z for _, _, z in p.verts)-beneath)
                self.assertLess(max(pieces), limit)

    def test_mapo_has_oil_stained_cubes_in_red_sauce(self):
        parts = self.plates[mapo_tofu].parts
        sauce, = [p for p in parts if p.name.startswith("酱汁底 · ")]
        red, green, _ = np.median(sauce.colors, axis=0)
        self.assertGreater(red, 2.4*green)
        cubes = [p for p in parts if p.name == "嫩豆腐"]
        self.assertGreaterEqual(len(cubes), 24)
        self.assertGreater(np.ptp([max(z for x, y, z in p.verts) for p in cubes]), 1.)
        for cube in cubes:
            self.assertLess(sauce.rough, cube.rough)
            self.assertTrue(2. < _volume(cube) < 11.)
            # 至少一大块切面仍浅黄，底角透出红油。
            r, g, b = np.asarray(cube.colors).T
            self.assertGreater(np.mean((g > 162) & (b > 68)), .12)
            self.assertGreater(np.mean((r > 155) & (g < 105)), .12)
        self.assertTrue({"牛肉末", "葱花", "花椒面"}.issubset(p.name for p in parts))

    def test_soft_tofu_sits_low_and_keeps_its_light_cut_faces(self):
        parts = self.plates[mapo_tofu].parts
        cubes = [p for p in parts if p.name == "嫩豆腐"]
        gravy = next(p for p in parts if p.name.startswith("酱汁底"))
        level = np.median([z for x, y, z in gravy.verts if hypot(x, y) < 6.])
        tops = np.array([max(z for x, y, z in p.verts) for p in cubes])
        with self.subTest(detail="多半在汁里，只有少数相靠"):
            self.assertLess(tops.max(), 3.)
            self.assertGreater(np.mean((tops > level) & (tops < 2.1*level)), .75)
        with self.subTest(detail="露出浅色刀面"):
            for p in cubes:
                z = np.asarray(p.verts)[:, 2]
                r, g, b = np.asarray(p.colors)[z >= z.max()-.23].T
                self.assertGreater(np.mean((r > 232) & (g > 202) & (b > 158)), .6)
        with self.subTest(detail="肉末点缀，不盖豆腐"):
            meat = [p for p in parts if p.name == "牛肉末"]
            self.assertTrue(.025 < _overhead(meat)/_overhead(cubes) < .16)

    def test_thin_chilli_oil_tints_the_top_apricot(self):
        # 看每块最上方两毫米的整体色调，免得浸入芡里的深红底角掩盖了白顶。
        faces = []
        for p in self.plates[mapo_tofu].parts:
            if p.name == "嫩豆腐":
                z = np.asarray(p.verts)[:, 2]
                faces.append(np.asarray(p.colors)[z >= z.max()-.2])
        r, g, b = np.concatenate(faces).T
        self.assertTrue(34 < np.median(r-g) < 61)
        self.assertTrue(36 < np.median(g-b) < 65)
        # 薄油染色后仍有深浅，保留露出的嫩芯。
        self.assertGreater(np.percentile(g, 90)-np.percentile(g, 10), 30.)
        self.assertGreater(np.percentile(b, 90), 182.)

    def test_pork_clings_to_long_purple_skinned_wedges(self):
        parts = self.plates[minced_pork_eggplant].parts
        strips = [p for p in parts if p.name == "带皮茄条"]
        self.assertGreaterEqual(len(strips), 16)
        for strip in strips:
            along = _lengthwise(strip)
            length = np.ptp(along)
            self.assertGreater(length, 3.6)
            self.assertTrue(.55 < _volume(strip)/length < 2.8)
            self.assertLess(strip.rough, .35)
            r, g, b = np.asarray(strip.colors).T
            # 紫皮沿茄条不断，前后两个斜切口都露出浅褐的瓤。
            self.assertGreater(np.ptp(along[(b > g+15) & (r < 160)]), .72*length)
            self.assertGreater(np.ptp(along[(r > 177) & (g > b+38)]), .9*length)
        mince = [p for p in parts if p.name == "猪肉末"]
        self.assertGreater(len(mince), 3*len(strips))
        self.assertGreater(max(z for p in mince for _, _, z in p.verts), 2.)

    def test_potato_is_pale_fine_julienne_with_flecks_of_pepper(self):
        parts = self.plates[sour_spicy_potato].parts
        cuts = [p for p in parts if p.name == "土豆丝"]
        self.assertGreater(len(cuts), 120)
        for cut in cuts:
            length = np.ptp(_lengthwise(cut))
            self.assertTrue(3. < length < 9.)
            self.assertTrue(.025 < _volume(cut)/length < .13)
            r, g, b = np.median(cut.colors, axis=0)
            self.assertTrue(r > 217 and g > 180 and g > b+24)
        self.assertTrue({"青椒丝", "红椒"}.issubset(p.name for p in parts))
        self.assertFalse(any(p.name.startswith("酱汁底") for p in parts))

    def test_potato_bends_in_thin_yellow_bundles(self):
        parts = self.plates[sour_spicy_potato].parts
        cuts = [p for p in parts if p.name == "土豆丝"]
        sections, bends = [], []
        for cut in cuts:
            axis = _lengthwise(cut)
            sections.append(_volume(cut)/np.ptp(axis))
            # 切口连线到丝条中段的横距，不能把竖向堆叠当成弯曲。
            xy = np.asarray(cut.verts)[:, :2]
            left = xy[axis < axis.min()+.24].mean(0)
            right = xy[axis > axis.max()-.24].mean(0)
            across = xy[abs(axis) < .15*np.ptp(axis)].mean(0) - left
            dx, dy = right-left
            bends.append(abs(across @ [-dy, dx])/hypot(dx, dy))
        with self.subTest(detail="薄丝"):
            self.assertLess(np.median(sections), .048)
        with self.subTest(detail="顺弧"):
            self.assertGreater(np.median(bends), .78)
        with self.subTest(detail="暖黄为主，辣椒少量"):
            r, g, _ = np.median(np.concatenate([c.colors for c in cuts]), axis=0)
            self.assertGreater(r-g, 27)
            self.assertLess(sum(p.name == "青椒丝" for p in parts), .035*len(cuts))
            self.assertLessEqual(sum(p.name == "红椒" for p in parts), 8)


if __name__ == "__main__":
    unittest.main()
