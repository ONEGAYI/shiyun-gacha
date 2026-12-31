"""TR01 食器压缩的手机尺寸静帧契约，不需要外部模型或设备。"""
from io import BytesIO
from math import radians, sin
import unittest

import numpy as np
from PIL import Image

import catalog_stills
from test_catalog_stills import QUAD, square
from tray_core import pack
from tray_quality import assess, failures


def plate(radius=.5, color=(.8, .6, .2)):
    return pack(square(radius, 0, color), QUAD)


class Framing(unittest.TestCase):
    def test_candidate_keeps_original_scale_in_both_views_without_changing_thumbnail(self):
        data = plate()
        before = catalog_stills.thumbnail(data)
        self.assertEqual(before.getpixel((96, 76)), (222, 162, 54, 255))
        self.assertEqual(before.getpixel((7, 76)), (222, 162, 54, 85))

        source = catalog_stills.Tray(data)
        smaller = catalog_stills.Tray(plate(.25))
        for size, angle in [((360, 285), 39), ((168, 132), 26)]:
            shot = smaller.photo(size, radians(angle), reference=source)
            self.assertEqual((shot.size, shot.mode), (size, "RGBA"))
            y, x = np.nonzero(np.asarray(shot)[:, :, 3] >= 128)
            width = np.ptp(x) + 1
            self.assertAlmostEqual(width, size[0] * .92 / 2, delta=1)
            self.assertAlmostEqual(np.ptp(y) + 1, width * sin(radians(angle)), delta=1)
        np.testing.assert_array_equal(before, catalog_stills.thumbnail(data))


class Quality(unittest.TestCase):
    def test_identical_and_small_color_rounding_are_accepted(self):
        original = plate()
        same = assess(original, original)
        self.assertTrue(all(type(value) is float for value in same.values()), same)
        self.assertEqual(same, dict(psnr_db=99., color_gt8=0., silhouette=0., patch_mae=0.))
        self.assertEqual(failures(same), [])
        rounded = assess(original, plate(color=(.804, .598, .2)))
        self.assertLess(rounded["psnr_db"], same["psnr_db"])
        self.assertEqual(failures(rounded), [])

    def test_transparent_background_does_not_dilute_a_cast_on_a_narrow_plate(self):
        def strip(red):
            v = square(.5, 0, (red, .6, .2))
            v[:, 2] *= .1
            return pack(v, QUAD)

        # 只改变红色通道约 6 级，若计入背景，全图 PSNR 会超过 50 dB。
        score = assess(strip(.8), strip(.822))
        self.assertLess(score["psnr_db"], 40)
        self.assertIn("PSNR", "".join(failures(score)))
        stronger = assess(strip(.8), strip(.85))
        self.assertGreater(stronger["color_gt8"], .9)
        self.assertIn("色差", "".join(failures(stronger)))

    def test_wrong_scale_and_clipped_enlargement_both_break_the_silhouette(self):
        for radius in [.25, .8]:
            score = assess(plate(), plate(radius))
            self.assertGreater(score["silhouette"], .25)
            self.assertIn("轮廓", "".join(failures(score)))

    def test_a_tiny_broken_texture_patch_fails_even_when_global_metrics_pass(self):
        def textured(red):
            v = square(.5, 0, (.8, .8, .8))
            v[:, 12:] = [(0, 0), (0, 1), (1, 1), (1, 0)]
            image = Image.new("RGB", (64, 64), (170, 170, 170))
            image.paste((red, 170, 170), (31, 31, 32, 33))
            png = BytesIO()
            image.save(png, format="PNG")
            return pack(v, QUAD, png.getvalue())

        score = assess(textured(170), textured(70))
        self.assertGreater(score["psnr_db"], 40)
        self.assertLess(score["color_gt8"], .01)
        self.assertEqual(score["silhouette"], 0)
        self.assertGreater(score["patch_mae"], 12)
        self.assertIn("局部", "".join(failures(score)))

    def test_damage_visible_only_at_low_angle_is_not_averaged_with_a_clean_view(self):
        def covered(red):
            # 中间的小块在 39° 被上层盖住，26° 才能从前方看到。
            base = square(.5, 0, (.8, .6, .2))
            filling = square(.045, .01, (red, .4, .2))
            lid = square(.39, .25, (.4, .5, .6))
            return pack(np.vstack((base, filling, lid)), np.vstack((QUAD, QUAD+4, QUAD+8)))

        original, damaged = covered(.5), covered(.58)
        np.testing.assert_array_equal(catalog_stills.Tray(original).photo((360, 285), radians(39)),
                                      catalog_stills.Tray(damaged).photo((360, 285), radians(39)))
        score = assess(original, damaged)
        self.assertGreater(score["psnr_db"], 40)
        self.assertLess(score["patch_mae"], 24)  # 与无损视角取平均就会漏判
        self.assertIn("局部", "".join(failures(score)))

    def test_each_gate_is_inclusive_and_independent(self):
        limits = dict(psnr_db=40., color_gt8=.03, silhouette=.002, patch_mae=12.)
        self.assertEqual(failures(limits), [])
        for key, value in limits.items():
            worse = value + (-.00001 if key == "psnr_db" else .00001)
            self.assertEqual(len(failures({**limits, key: worse})), 1, key)


if __name__ == "__main__":
    unittest.main()
