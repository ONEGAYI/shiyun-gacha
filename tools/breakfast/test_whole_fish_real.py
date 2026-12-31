"""整鱼实模：沿鱼盘长轴量鱼体、斜刀、配料承托和落盘余量。单位为厘米。"""
import unittest

import numpy as np

from kitchen import Kitchen
from noodler import _Surface
from tray_mesh import RIGID
from whole_fish import braised_fish, steamed_bass


class WholeFish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plates = {}
        cls.axes = {}
        for recipe in (steamed_bass, braised_fish):
            k = Kitchen()
            recipe(k)
            k.validate()
            cls.plates[recipe] = k.parts
            plate, = (p for p in k.parts if p.name.startswith("长碟"))
            _, axes = np.linalg.eigh(np.cov(np.asarray(plate.verts)[:, :2].T))
            x, y = axes[:, 1]*np.sign(axes[0, 1])
            cls.axes[recipe] = np.array([[x, -y], [y, x]])

    def along(self, recipe, name):
        part, = (p for p in self.plates[recipe] if p.name.startswith(name))
        return (np.asarray(part.verts)[:, :2] @ self.axes[recipe]).T

    def test_whole_fish_has_a_closed_body_fins_and_widening_tail(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                x, y = self.along(recipe, "整鱼")
                head, _ = self.along(recipe, "鱼眼")
                tail, fan = self.along(recipe, "尾鳍")
                self.assertLess(head.mean(), x.min()+.18*np.ptp(x))
                self.assertGreater(tail.max()-x.max(), 2.7)
                self.assertLess(tail.min(), x.max()-.25)
                self.assertGreater(np.ptp(fan), 1.8*np.ptp(y[x > x.max()-1]))
                self.assertGreater(tail.max()-max(tail[abs(fan-np.mean(fan)) < .4]), .55)
                for fin in ("背鳍", "胸鳍", "臀鳍"):
                    self.assertTrue(any(p.name == fin and len(p.faces) > 20 for p in parts))
                body, = (p for p in parts if p.name.startswith("整鱼"))
                xyz, f = np.array(body.verts), np.array(body.faces)
                a, b = f.ravel(), np.roll(f, 1, axis=1).ravel()
                np.testing.assert_array_equal(np.sort(a*len(x)+b), np.sort(b*len(x)+a))
                self.assertGreater(np.ptp(x), 20.)
                self.assertGreater(np.ptp(xyz[:, 2]), 3.5)
                self.assertGreater(np.ptp(x[xyz[:, 2] <= .01]), 7.)

    def test_cuts_cross_the_flank_at_an_angle_and_open_into_the_flesh(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                top = _Surface()
                top.add(next(p for p in parts if p.name.startswith("整鱼")))
                # 相距两厘米的两条长剖线上找凹下去的刀口；不接受贴在皮上的色条。
                rows = []
                for y in (-1., 1.):
                    xx = np.arange(-7., 7., .06)
                    z = np.array([top(*(self.axes[recipe] @ [x, y])) for x in xx])
                    dip = np.minimum(z[:-30], z[30:])-z[15:-15]
                    dx = xx[15:-15][dip > .27]
                    cuts = [group.mean() for group in np.split(dx, np.where(np.diff(dx) > .55)[0]+1)
                            if len(group)]
                    self.assertGreaterEqual(len(cuts), 3, cuts)
                    rows.append(cuts)
                shift = [min(abs(a-b) for b in rows[1]) for a in rows[0]]
                self.assertGreater(np.median(shift), .35)

    def test_sauce_holds_still_and_sliding_fish_clears_the_rim(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                plate, = (p for p in parts if p.name.startswith("长碟"))
                well = _Surface()
                well.add(plate)
                x, y = self.along(recipe, "长碟")
                diameter = np.ptp(x)
                self.assertGreater(diameter, 1.5*np.ptp(y))
                sauce, = (p for p in parts if p.name.startswith("酱汁底 · "))
                self.assertAlmostEqual(min(z for _, _, z in sauce.verts), 0.)
                self.assertLess(sauce.rough, .21)
                self.assertGreater(np.ptp(sauce.verts, axis=0)[0], .57*diameter)
                self.assertLess(max(well(x, y) for x, y, z in sauce.verts), .01)
                movable = [p for p in parts if p.name.split("·")[0].strip() not in RIGID]
                for p in parts:
                    stays = p is plate or p is sauce or p.name == "香油花"
                    self.assertEqual(p not in movable, stays, p.name)
                # 还原 tray_mesh 正面的旋转，同时取两个水平分量的最坏偏移。
                for a in (-.014, .014):
                    for b in (-.0105, .0105):
                        dx, dy = diameter*np.array([a+.11*b, .11*a-b])/np.hypot(1, .11)
                        for p in movable:
                            for x, y, z in p.verts:
                                floor = well(x+dx, y+dy)
                                self.assertGreaterEqual(floor, 0., p.name)
                                self.assertGreaterEqual(z+.001, floor, p.name)

    def test_toppings_follow_the_real_cut_surface(self):
        for recipe, parts in self.plates.items():
            top = _Surface()
            for part in parts:
                if part.name in ("葱丝", "姜丝", "红椒丝", "葱花", "蒜瓣", "姜片", "红椒"):
                    contact = min(z-top(x, y) for x, y, z in part.verts)
                    self.assertTrue(-.10 < contact < .025, (recipe.__name__, part.name, contact))
                if part.name.split("·")[0].strip() not in RIGID:
                    top.add(part)

    def test_face_and_fin_roots_touch_the_same_body(self):
        for recipe, parts in self.plates.items():
            with self.subTest(recipe=recipe.__name__):
                top = _Surface()
                top.add(next(p for p in parts if p.name.startswith("整鱼")))
                for part in parts:
                    if part.name.endswith("鳍") or part.name in ("鱼眼", "鱼唇"):
                        gap = [z-top(x, y) for x, y, z in part.verts]
                        self.assertLess(min(gap), .05, part.name)
                        self.assertGreater(max(gap), .06, part.name)

    def test_bass_is_slender_with_pale_belly_and_long_julienne(self):
        parts = self.plates[steamed_bass]
        x, y = self.along(steamed_bass, "整鱼")
        self.assertGreater(np.ptp(x)/np.ptp(y), 2.6)
        fish = next(p for p in parts if p.name.startswith("整鱼"))
        tones = np.array(fish.colors)[np.asarray(fish.verts)[:, 2] > 1.5]
        self.assertGreater(np.mean(tones.min(axis=1) > 178), .18)
        self.assertGreater(np.mean(tones.max(axis=1) < 130), .04)
        threads = [p for p in parts if p.name == "葱丝"]
        self.assertGreaterEqual(len(threads), 8)
        self.assertGreater(np.median([np.linalg.norm(np.ptp(p.verts, axis=0)) for p in threads]), 4.)
        self.assertIn("姜丝", {p.name for p in parts})
        # 丝搭在鱼身上，不层层架成过高的拱；至少一半有一端垂到近侧的鱼腹。
        top = _Surface()
        top.add(fish)
        for p in threads:
            self.assertLess(min(z-top(x, y) for x, y, z in p.verts), 1.5)
        front = [min((np.asarray(p.verts)[:, :2] @ self.axes[steamed_bass])[:, 1]) for p in threads]
        self.assertLess(np.median(front), -1.5)

    def test_braised_carp_has_a_deep_back_glazed_skin_and_chopped_onions(self):
        parts = self.plates[braised_fish]
        x, y = self.along(braised_fish, "整鱼")
        self.assertLess(np.ptp(x)/np.ptp(y), 2.35)
        fish = next(p for p in parts if p.name.startswith("整鱼"))
        r, g, b = np.array(fish.colors).T
        self.assertGreater(np.median(r-g), 63)
        self.assertLess(np.median(b), 56)
        self.assertGreater(np.ptp(np.percentile(r, [5, 95])), 77)
        self.assertLess(fish.rough, .23)
        # 金棕煎皮要从较深的酱汁中分出来。
        pool = next(p for p in parts if p.name.startswith("酱汁底"))
        skin_red = np.median(r[np.asarray(fish.verts)[:, 2] > 2.2])
        self.assertGreater(skin_red - np.median(np.asarray(pool.colors)[:, 0]), 28.)
        rings = [p for p in parts if p.name == "葱花"]
        self.assertGreaterEqual(len(rings), 10)
        for ring in rings:
            self.assertLess(max(np.ptp(ring.verts, axis=0)), .95)
        self.assertTrue({"姜片", "蒜瓣"}.issubset(p.name for p in parts))


if __name__ == "__main__":
    unittest.main()
