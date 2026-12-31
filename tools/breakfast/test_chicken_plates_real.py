"""从成品几何检查辣子鸡和白切鸡的刀口、表皮、承托和蘸碟。单位：厘米。"""
from dataclasses import replace
import unittest

import numpy as np

from chicken_plates import chilli_chicken, poached_chicken
from compact import _round_positions
from kitchen import Kitchen
from noodler import _Surface
from test_wok_favorites_real import _pierced
from tray_mesh import RIGID, from_kitchen, refine_tops


def _parts(k, name):
    return [p for p in k.parts if p.name == name]


def _mobile(p):
    return p.name.split("·")[0].strip() not in RIGID


def _xy(p):
    return np.asarray(p.verts)[:, :2]


class ChickenPlates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hot, cls.cold = Kitchen(), Kitchen()
        for make, k in ((chilli_chicken, cls.hot), (poached_chicken, cls.cold)):
            make(k)
            k.validate()

    def test_serving_motion_clears_plate_and_dipping_dish(self):
        for k in (self.hot, self.cold):
            plate, = _parts(k, "青釉 · 碟")
            diameter = np.ptp(_xy(plate)[:, 0])
            # 取横纵滑移同时达到极值；瓷盘内沿按弦心距计算。
            drift = diameter * np.hypot(.014, .0105)
            food = np.vstack([p.verts for p in k.parts if _mobile(p)])
            x, y, z = food.T
            width = np.interp(z, [0, .144, .475, .93, 1.24],
                              [.39, .412, .44, .465, .4825]) * diameter
            self.assertAlmostEqual(z.min(), 0.)
            self.assertLess(z.max(), diameter/3)  # 碟装菜拢成缓坡，不能在边上架出高塔。
            self.assertGreater((width*np.cos(np.pi/64)-np.hypot(x, y)).min(), drift)
            self.assertGreater(np.ptp(x), .62*diameter)
            for cup in _parts(k, "青釉 · 蘸碟"):
                center = _xy(cup).mean(0)
                rim = np.ptp(_xy(cup)[:, 0])/2
                self.assertGreater(np.linalg.norm(food[:, :2]-center, axis=1).min(), rim+drift)

    def test_chicken_rests_on_plate_or_other_pieces(self):
        for k in (self.hot, self.cold):
            top = _Surface()
            for p in k.parts:
                if not _mobile(p):
                    continue
                gap = min(z-max(0., top(x, y)) for x, y, z in p.verts)
                self.assertTrue(-.13 <= gap <= .01, (p.name, gap))
                top.add(p)
            self.assertGreater(top(0., 0.), 1.6)

    def test_chilli_chicken_is_dry_and_tossed_with_hollow_red_peppers(self):
        nuggets = _parts(self.hot, "酥鸡块")
        peppers = _parts(self.hot, "干辣椒段")
        self.assertGreaterEqual(len(nuggets), 30)
        self.assertGreaterEqual(len(peppers), len(nuggets))
        self.assertFalse(any(p.name.startswith("酱汁底") for p in self.hot.parts))
        # 碟底也应当有散落的干椒，不能把椒段整层架到肉堆顶上。
        self.assertGreaterEqual(sum(np.min(p.verts, axis=0)[2] < .01 for p in peppers), 6)
        self.assertGreater(len(_parts(self.hot, "白芝麻")), 25)
        for p in nuggets:
            self.assertTrue(1.1 < np.ptp(p.verts, axis=0)[2] < 3.)
            r, g, b = np.asarray(p.colors).T
            self.assertGreater(np.median(r-g), 55)
            self.assertGreater(np.median(g-b), 36)
            self.assertGreater(np.ptp(g), 68)  # 金黄脆棱和焦褐凹处
        lengths = []
        for p in peppers:
            # 薄壁绕回内侧，椒段有贯通的孔而不是两端封死的红柱。
            f = np.asarray(p.faces)
            edges = f.ravel()*len(p.verts) + np.roll(f, 1, axis=1).ravel()
            twins = edges%len(p.verts)*len(p.verts) + edges//len(p.verts)
            np.testing.assert_array_equal(np.sort(edges), np.sort(twins))
            self.assertEqual(len(p.verts)-len(f)//2, 0)
            lengths.append(np.ptp(np.asarray(p.verts), axis=0).max())
            r, g, _ = np.asarray(p.colors).T
            self.assertGreater(np.median(r-g), 80)
            self.assertGreater(np.ptp(r), 65)
        self.assertGreater(np.ptp(lengths), 1.)

    def test_pepper_inner_walls_follow_the_wrinkles(self):
        # 椒尖很窄，还需在整盘 L3 量化后的坐标上检查一次内壁有没有穿出。
        v, f = refine_tops(*from_kitchen(self.hot))
        xyz = v[:, :3].astype("<f4").astype(float)
        _round_positions(xyz, f, 8192)
        xyz *= np.ptp(_xy(_parts(self.hot, "青釉 · 碟")[0])[:, 0])
        start = 0
        for p in self.hot.parts:
            end = start+(len(p.verts) if p.smooth else len(p.faces)*3)
            if p.name == "干辣椒段":
                self.assertFalse(_pierced(p))
                self.assertFalse(_pierced(replace(p, verts=xyz[start:end])))
            start = end

    def test_poached_cuts_show_skin_over_pale_meat_and_bone(self):
        cuts = _parts(self.cold, "连皮斩件")
        self.assertGreaterEqual(len(cuts), 11)
        nearest = min(cuts, key=lambda p: np.mean(_xy(p)[:, 1]))
        self.assertAlmostEqual(np.min(nearest.verts, axis=0)[2], 0.)
        front = bones = 0
        for p in cuts:
            v = np.asarray(p.verts)
            r, g, b = np.asarray(p.colors).T
            skin = (r > 206) & (g > 154) & (b < 125)
            meat = (r > 185) & (b > 139)
            self.assertGreater(skin.mean(), .12)
            self.assertGreater(meat.mean(), .12)
            self.assertGreater(v[skin, 2].mean(), v[meat, 2].mean()+.43)
            self.assertGreater(np.ptp(v[:, 0]), 1.25*np.ptp(v[:, 1]))
            self.assertLess(p.rough, .29)
            # 斩面朝正镜头露肉，不把皮压成一整张没切开的黄色盖子。
            depth = v @ [.11, -1., 0.]
            front += int(np.count_nonzero(meat & (depth > depth.mean()+.55)) >= 12)
            bones += int(np.any(r < 132))
        self.assertGreaterEqual(front, 7)
        self.assertGreaterEqual(bones, 3)
        leg, = _parts(self.cold, "白切鸡腿")
        self.assertGreater(np.ptp(leg.verts, axis=0).max(), 5.)

    def test_dipping_dish_holds_chopped_ginger_and_scallion(self):
        cup, = _parts(self.cold, "青釉 · 蘸碟")
        oil, = _parts(self.cold, "酱汁底 · 姜葱油")
        self.assertFalse(_mobile(cup) or _mobile(oil))
        center = _xy(cup).mean(0)
        self.assertAlmostEqual(np.min(cup.verts, axis=0)[2], 0.)
        lip = np.max(cup.verts, axis=0)[2]
        surface = np.max(oil.verts, axis=0)[2]
        self.assertTrue(.12 < lip-surface < .6)
        size = np.ptp(_xy(oil)[:, 0])/2
        self.assertGreater(size, 2.)
        diameter = np.ptp(_xy(_parts(self.cold, "青釉 · 碟")[0])[:, 0])
        for name in ("姜末", "葱末"):
            bits = [p for p in self.cold.parts if p.name.split("·")[-1].strip() == name]
            self.assertGreater(len(bits), 12)
            for p in bits:
                self.assertFalse(_mobile(p))
                z = np.asarray(p.verts)[:, 2]
                self.assertTrue(z.min() < surface < z.max() < lip)
                reach = np.linalg.norm(_xy(p)-center, axis=1).max()
                self.assertLess(reach + diameter*.0175, size)


if __name__ == "__main__":
    unittest.main()
