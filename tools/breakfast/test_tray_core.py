"""独立制作套件的 TR01 契约；第三方不需要配方表或 Blender。"""
import struct
import unittest

import numpy as np

from kitchen import Kitchen


class TrayCoreTest(unittest.TestCase):
    def test_tableware_and_author_defined_parts_export_without_a_recipe(self):
        from tray_core import from_kitchen, pack, refine_tops

        k = Kitchen()
        k.plate()
        k.box("糖汁 · 底", (0, 0, .1), (6, 6, .2), "8d5617")
        k.box("面皮", (0, 0, .7), (4, 4, 1), "fff6dc")
        k.box("豆浆", (2, 0, 2), (1, 1, 1), "ebd49a")
        k.validate()
        # 同名也不借用别的包的刚性规则；只有标准食器和指定的糖汁不动。
        v, f = from_kitchen(k, rigid={"糖汁"}, dough_light={"面皮": .65})
        np.testing.assert_array_equal(v[:-72, 11], 0.)
        np.testing.assert_array_equal(v[-72:, 11], 1.)
        np.testing.assert_array_equal(v[:, 12], -1.)
        np.testing.assert_array_equal(v[:-72, 13], -1.)
        np.testing.assert_array_equal(v[-72:-36, 13], .65)
        np.testing.assert_array_equal(v[-36:, 13], -1.)
        self.assertAlmostEqual(v[:, 1].min(), 0.)
        self.assertAlmostEqual(np.ptp(v[:, (0, 2)], axis=0).max(), 1.)

        dense, faces = refine_tops(v, f)
        self.assertGreater(len(faces), len(f))
        np.testing.assert_array_equal(dense[:len(v)], v)
        data = pack(dense, faces)
        self.assertEqual(struct.unpack_from("<4sIII", data), (b"TR01", len(dense), faces.size, 0))
        self.assertEqual(len(data), 16 + 56*len(dense) + 4*faces.size)
