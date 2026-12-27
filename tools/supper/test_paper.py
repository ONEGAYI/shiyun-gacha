"""《折夜成席》：只用色块替换桌面和食器，离线验收独立镜头。"""
import unittest
from unittest.mock import Mock, patch

import numpy as np

if __package__:
    from . import paper
else:
    import paper


class PaperTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        table = np.full((1280, 720, 3), (40, 26, 18), np.uint8)
        empty = np.zeros((460, 640, 4), np.uint8)
        full = empty.copy()
        full[100:405, 44:596] = (13, 239, 191, 255)
        for im in (table, empty, full):
            im.flags.writeable = False
        cls.frame = staticmethod(paper.build(table, empty, full))

    def test_independent_frames_and_one_fixed_dish(self):
        def footprint(t):
            shot = self.frame(t)
            self.assertEqual((shot.shape, shot.dtype), ((1280, 720, 3), np.uint8))
            # 热气可以提亮，但色块四条边必须留在原地。
            b, g, r = shot.astype(np.int16).transpose(2, 0, 1)
            return (g - b > 200) & (r - b > 156)

        expected = np.zeros((1280, 720), bool)
        expected[640:945, 84:636] = True
        last = self.frame(269/30)
        self.assertFalse(footprint(5.9).any())
        for t in (7.2, 7.8, 269/30):
            np.testing.assert_array_equal(footprint(t), expected)
        np.testing.assert_array_equal(self.frame(269/30), last)

    def test_one_sheet_closes_and_all_four_petals_flatten(self):
        def indigo(t):
            b, g, r = self.frame(t).astype(int).transpose(2, 0, 1)
            return (b > 56) & (b > r + 16)

        start = indigo(0.)
        self.assertGreater(start[:440].mean(), .76)
        box = indigo(4.8)
        self.assertLess(box.mean(), .25)
        self.assertGreater(box[400:800, 160:560].mean(), .33)
        self.assertFalse(box[950:].any())
        # 四壁扑平时一圈金光掠过，不能靠色相认边。检查四臂纸纹覆盖，
        # 和纸折四角之间露出的素桌，排除整幅淡入。
        mat = self.frame(6.).astype(np.int16)
        for region in (np.s_[490:585, 285:435], np.s_[990:1100, 285:435],
                       np.s_[690:880, :90], np.s_[690:880, 630:]):
            self.assertGreater(np.abs(np.diff(mat[region], axis=0)).mean(), 3.)
        self.assertLess(np.abs(np.diff(mat[980:1080, :110], axis=0)).mean(), 1.)

    def test_moon_and_wax_catch_light_above_the_table(self):
        def gold(t, crop):
            b, g, r = self.frame(t)[crop].transpose(2, 0, 1)
            return (r > 220) & (g > 148) & (b < 199)

        self.assertGreater(gold(.2, np.s_[:370, 180:540]).sum(), 2500)
        self.assertGreater(gold(4.8, np.s_[410:670, 275:445]).sum(), 1600)

    def test_city_reflections_move_before_camera_dollies(self):
        start = self.frame(0.)[940:1200]
        next_beat = self.frame(.13)[940:1200]
        changes = np.abs(start.astype(int) - next_beat)
        self.assertGreater((changes[:, :, 2] > 25).sum(), 160)

    def test_foley_follows_press_open_and_landing(self):
        mix = Mock()
        with patch.dict('sys.modules', foley=Mock()):
            paper.foley(mix)
        contacts = [call.args[1] for call in mix.cut.call_args_list]
        self.assertTrue(any(4.20 <= t <= 4.27 for t in contacts))
        self.assertTrue(any(5.97 <= t <= 6.03 for t in contacts))
        mix.china.assert_called_once()
        self.assertAlmostEqual(mix.china.call_args.args[0], 6.90)


if __name__ == "__main__":
    unittest.main()
