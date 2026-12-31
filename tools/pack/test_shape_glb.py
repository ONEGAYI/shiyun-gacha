"""SDK 导出单个食器时保留贴图接缝，不夹带原场景。"""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from glb import Glb
from shape_glb import write_shape


class ShapeTest(unittest.TestCase):
    def test_corner_uv_seams_and_flat_faces(self):
        texture = Image.new("RGB", (8, 16), "#866521")
        xyz = np.array([[(0, 0, 0), (0, 0, 1), (1, 0, 0)]], float)
        uv = np.array([[(0, 0), (0, 16), (8, 0)]], float)
        seam = uv.copy()
        seam[0, 0] = [4, 8]
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "plate.glb"
            write_shape(path, texture, (xyz, uv), (xyz, seam), (xyz*0, uv))
            mesh = Glb(path.read_bytes())
        self.assertEqual(4, len(mesh.values(0, "POSITION")))
        st = mesh.values(1, "TEXCOORD_0")
        idx = mesh.values(2, "indices").reshape(-1)
        np.testing.assert_array_equal(st[idx], np.vstack([uv, seam]).reshape(-1, 2) / texture.size)
        with Image.open(BytesIO(mesh.view(3)[0])) as atlas:
            self.assertEqual(texture.size, atlas.size)

    def test_empty_surface_does_not_replace_a_good_file(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "egg.glb"
            path.write_bytes(b"old")
            with self.assertRaisesRegex(ValueError, "三角"):
                write_shape(path, Image.new("RGB", (1, 1)), (np.zeros((1, 3, 3)), np.zeros((1, 3, 2))))
            self.assertEqual(b"old", path.read_bytes())
