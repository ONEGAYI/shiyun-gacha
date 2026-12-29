"""用普通 build 命令和正式烘焙原件对照。无重资产时只跑独立的排序与清单测试。"""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

CLI = Path(__file__).with_name("cli.py")
ART = CLI.resolve().parents[2] / "art" / "pack"


class BasePackTest(unittest.TestCase):
    def test_build_keeps_author_food_order_and_does_not_package_the_order_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            root = out / "src"
            subprocess.run([sys.executable, "-B", CLI, "init", root], check=True)
            tea = root / "assets/home/food/tea/food.json"
            tea.parent.mkdir()
            tea.write_text('{"name":"茶"}', encoding="utf-8")
            order = out / "foods.txt"
            order.write_text("home:food/tea\nhome:food/noodles\n", encoding="utf-8")
            cmd = [sys.executable, "-B", CLI, "build", root, "-o", out / "demo.sypack", "--food-order", order]
            subprocess.run(cmd, check=True)
            with zipfile.ZipFile(out / "demo.sypack") as archive:
                self.assertEqual(["manifest.json", "assets/home/food/tea/food.json",
                                  "assets/home/food/noodles/food.json"], archive.namelist())
            order.write_text("home:food/unknown\n", encoding="utf-8")
            self.assertNotEqual(0, subprocess.run(cmd).returncode)

    def test_official_rows_have_no_missing_labels_or_duplicate_ids(self):
        source = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))
        rows = source["foods"]
        self.assertEqual(21, len(rows))
        self.assertEqual(21, len({row["model"] for row in rows}))
        self.assertEqual(21, len({row["id"] for row in rows}))
        facets = source["facets"]
        self.assertEqual(19, sum(len(f["tags"]) for f in facets.values()))
        for row in rows:
            self.assertTrue(row["categories"])
            tags = set(row["tags"])
            for axis in facets.values():
                self.assertTrue(tags.intersection(axis["tags"]), row)
                tags.difference_update(axis["tags"])
            self.assertFalse(tags)

    @unittest.skipUnless(os.getenv("SHIYUN_BASE_PACK"), "请同时提供 SHIYUN_BASE_PACK 和 SHIYUN_BAKED")
    def test_official_meshes_letters_and_egg_atlas_match_the_original_bake(self):
        import numpy as np
        from PIL import Image
        from io import BytesIO
        from tray_model import validate

        def arrays(data):
            _, n, m, _ = struct.unpack_from("<4sIII", data)
            return (np.frombuffer(data, "<f4", n*14, 16).reshape(-1, 14),
                    np.frombuffer(data, "<u4", m, 16 + n*56).reshape(-1, 3))

        source = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))
        root = Path(os.environ["SHIYUN_BAKED"])
        with zipfile.ZipFile(os.environ["SHIYUN_BASE_PACK"]) as pack:
            folders = [path.removesuffix("food.json") for path in pack.namelist() if path.endswith("/food.json")]
            self.assertEqual(["assets/shiyun/food/" + item["id"] + "/" for item in source["foods"]], folders)
            for row, folder in zip(source["foods"], folders):
                key = row["model"]
                mesh = "dinner-bowl" if key == "braise" else "feast-trays"
                signs = "dinner-bowl" if key == "braise" else "feast-signs"
                original = (root / mesh / "assets/feast/mesh" / (key + ".tray")).read_bytes()
                title = (root / signs / "assets/feast/ink" / (key + ".png")).read_bytes()
                self.assertEqual(title, pack.read(folder + "lettering.png"))
                with Image.open(pack.open(folder + "preview.webp")) as image:
                    self.assertEqual((192, 152), image.size)
                    self.assertIsNotNone(image.getbbox())
                new = pack.read(folder + "model.tray")
                if key != "tea_egg":
                    self.assertEqual(original, new)
                    continue
                old, faces = arrays(original)
                points, indices = arrays(new)
                np.testing.assert_array_equal(old[:, :12], points[:, :12])
                atlas = Image.open(BytesIO(original[16+old.nbytes+faces.nbytes:])).convert("RGB")
                first = 0
                for slot in validate(new):
                    mobile = int(slot.name == "egg")
                    top, width, height = (1200, 1024, 512) if mobile else (16, 896, 1152)
                    mask = old[:, 11] == mobile
                    count = slot.count // 3
                    np.testing.assert_array_equal(faces[mask[faces[:, 0]]], indices[first:first+count])
                    first += count
                    np.testing.assert_allclose(points[mask, 12:] * [width, height] + [0, top],
                                               old[mask, 12:] * atlas.size, rtol=0, atol=.0002)
                    with Image.open(pack.open(folder + "textures/" + slot.name + ".png")) as image:
                        self.assertEqual(atlas.crop((0, top, width, top + height)).tobytes(),
                                         image.convert("RGB").tobytes())
                    self.assertEqual(slot.name + "-v1", slot.layout)
                self.assertEqual(21888, first)
