"""单测用 unittest discover；实图验收用 python -B test_catalog_stills.py <feast/catalog>。"""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

from catalog_stills import render, thumbnail
from tray_core import pack


def square(radius, height, rgb):
    # TR01 的 +Y 朝上，+Z 在近处。远边对应 PNG 的顶行。
    v = np.zeros((4, 14))
    v[:, :3] = [(-radius, height, -radius), (-radius, height, radius),
                (radius, height, radius), (radius, height, -radius)]
    v[:, 4] = 1.
    v[:, 6:9] = rgb
    v[:, 9:11] = .4, 1.
    v[:, 12:] = -1.
    return v


QUAD = np.array([[0, 1, 2], [0, 2, 3]])


class Stills(unittest.TestCase):
    def test_front_food_and_plate_are_both_visible_in_either_face_order(self):
        food = square(.18, .06, (1, 0, 0))
        plate = square(.5, 0, (0, 0, 1))
        v, f = np.vstack((food, plate)), np.vstack((QUAD, QUAD+4))
        still = thumbnail(pack(v, f))
        self.assertEqual((still.size, still.mode), ((192, 152), "RGBA"))
        self.assertEqual(still.getpixel((0, 0))[3], 0)
        self.assertGreater(still.getpixel((96, 76))[0], 180)
        self.assertGreater(still.getpixel((36, 76))[2], 180)
        np.testing.assert_array_equal(still, thumbnail(pack(v, f[::-1])))

    def test_atlas_is_sampled_from_the_top_and_multiplied_by_tray_tint(self):
        atlas = Image.new("RGB", (2, 2))
        atlas.putdata([(255, 0, 0)]*2 + [(0, 255, 0)]*2)
        png = BytesIO()
        atlas.save(png, format="PNG")
        v = square(.5, 0, (.5, 1., 1.))
        v[:, 12:] = [(0, 0), (0, 1), (1, 1), (1, 0)]
        still = thumbnail(pack(v, QUAD, png.getvalue()))
        self.assertTrue(80 < still.getpixel((96, 44))[0] < 180)
        self.assertGreater(still.getpixel((96, 108))[1], 180)

    def test_filenames_come_from_mesh_keys(self):
        with TemporaryDirectory() as tmp:
            mesh = Path(tmp)
            out = mesh / "catalog"
            for name in ("soy_milk", "tea_egg", "custom_key"):
                (mesh / (name+".tray")).write_bytes(pack(square(.5, 0, (1, 1, 1)), QUAD))
            render(mesh, out)
            self.assertEqual({p.name for p in out.iterdir()},
                             {"soy_milk.png", "tea_egg.png", "custom_key.png"})

    def test_absent_meshes_do_not_produce_a_successful_empty_catalog(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "tray"):
                render(Path(tmp), Path(tmp) / "catalog")


class Assets(unittest.TestCase):
    def check_folder(self, folder):
        lock = Path(__file__).resolve().parents[2] / "art/official.lock.json"
        rows = json.loads(lock.read_text(encoding="utf-8"))["catalog"]["foods"]
        expected = {row["model"] for row in rows} - {"braise"}
        self.assertEqual({p.stem for p in folder.glob("*.png")}, expected)
        for key in sorted(expected):
            path = folder / (key+".png")
            with Image.open(path) as im:
                self.assertEqual((im.size, im.mode), ((192, 152), "RGBA"))
                bounds = im.getchannel("A").getbbox()
                print(key, bounds, path.stat().st_size, "bytes")
                self.assertIsNotNone(bounds, key)
                x, y, r, b = bounds
                self.assertGreaterEqual(min(x, y, 192-r, 152-b), 3, key)
                self.assertLessEqual(max(abs(x+r-192), abs(y+b-152)), 4, key)
                self.assertGreater(max((r-x)/192, (b-y)/152), .85, key)
                rgba = np.array(im)
                inner = rgba[rgba[:, :, 3] == 255, :3]
                self.assertGreater(len(inner), 5000, key)
                self.assertGreater(inner.std(), 13, key)
                self.assertLessEqual(path.stat().st_size, 40*1024, key)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        unittest.main()
    else:
        Assets().check_folder(Path(sys.argv[1]))
