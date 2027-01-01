"""只给外部作者目录、TR01 和题字，从套件 API 验到资源包与清单。"""
from contextlib import redirect_stderr
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "breakfast"))
import collection


def triangle():
    # 独立于建模器的最小实模：居中、落地、直径 1，法线向上。
    vertices = [(-.5, 0, -.5), (0, 0, .5), (.5, 0, -.5)]
    points = b"".join(struct.pack("<14f", *xyz, 0, 1, 0, 1, .7, .3, .5, 1, 0, -1, 0) for xyz in vertices)
    return struct.pack("<4sIII", b"TR01", 3, 3, 0) + points + struct.pack("<3I", 0, 1, 2)


class CollectionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.catalog = self.root / "校 园.json"
        self.source = {
            "facets": {"flavor": {"name": "口味", "tags": {"sweet": "甜", "plain": "原味"}}},
            "foods": [
                {"id": "waffle", "model": "grid", "name": "格子饼", "categories": ["点心"],
                 "tags": ["sweet"], "aliases": ["华夫饼"], "description": "现烤"},
                {"id": "bun", "model": "small", "name": "小面包", "categories": ["面包"], "tags": ["plain"]},
            ],
        }
        self.meshes = self.root / "models"
        self.ink = self.root / "signs"
        self.meshes.mkdir()
        self.ink.mkdir()
        for key in ("grid", "small"):
            (self.meshes / (key + ".tray")).write_bytes(triangle())
            Image.new("RGB", (8, 12), "red").save(self.ink / (key + ".png"))
        self.manifests = {}
        self.outputs = {}
        self.add_pack("snacks")
        self.report = self.root / "table" / "catalog.csv"

    def add_pack(self, name):
        manifest = self.root / (name + ".json")
        manifest.write_text(json.dumps({"format": 1, "id": "@campus/" + name, "name": name,
                                        "version": "1.0.0", "authors": ["校园"]}), encoding="utf-8")
        self.manifests[name] = manifest
        self.outputs[name] = self.root / "packs" / (name + ".sypack")

    def build(self, **options):
        self.catalog.write_text(json.dumps(self.source), encoding="utf-8")
        collection.build(self.catalog, namespace="campus", manifests=self.manifests, meshes=self.meshes,
                         lettering=self.ink, outputs=self.outputs, report=self.report, **options)

    def test_pack_and_report_inherit_their_own_output_directory(self):
        targets = [self.outputs["snacks"], self.report]
        replace = Path.replace
        installed = []

        def install(source, target):
            if target in targets:
                installed.append((target, source.parent))
            return replace(source, target)

        with patch.object(Path, "replace", install):
            self.build()
        self.assertEqual([(p, p.parent) for p in targets], installed)

    def test_single_pack_preserves_order_labels_assets_and_actual_cost(self):
        self.build()
        with self.report.open(encoding="utf-8", newline="") as report:
            rows = list(csv.DictReader(report))
        self.assertEqual(["campus:food/waffle", "campus:food/bun"], [r["food_id"] for r in rows])
        self.assertEqual(("grid", "TR01", "1", "snacks"), tuple(rows[0][k] for k in ("key", "kind", "triangles", "pack")))
        with ZipFile(self.outputs["snacks"]) as archive:
            prefix = "assets/campus/food/waffle/"
            self.assertEqual(["manifest.json", prefix + "food.json", "assets/campus/food/bun/food.json"],
                             archive.namelist()[:3])
            self.assertEqual(self.manifests["snacks"].read_bytes(), archive.read("manifest.json"))
            self.assertEqual({"name": "格子饼", "categories": ["点心"], "tags": ["campus:tag/sweet"],
                              "aliases": ["华夫饼"], "description": "现烤"}, json.loads(archive.read(prefix + "food.json")))
            self.assertEqual({"name": "甜", "facet": "campus:facet/flavor"},
                             json.loads(archive.read("assets/campus/tag/sweet.json")))
            self.assertEqual({"name": "口味"}, json.loads(archive.read("assets/campus/facet/flavor.json")))
            self.assertEqual(triangle(), archive.read(prefix + "model.tray"))
            self.assertEqual((self.ink / "grid.png").read_bytes(), archive.read(prefix + "lettering.png"))
            with Image.open(BytesIO(archive.read(prefix + "preview.webp"))) as image:
                self.assertEqual(("WEBP", (192, 152)), (image.format, image.size))
                self.assertIsNotNone(image.getbbox())
            cost = sum(f.compress_size for f in archive.infolist() if f.filename.startswith(prefix))
            self.assertEqual(cost, int(rows[0]["packed_bytes"]))

    def test_batch_preserves_previous_outputs_when_second_pack_fails(self):
        self.add_pack("bakery")
        self.source["foods"][1]["pack"] = "bakery"
        self.build(default_pack="snacks")
        with ZipFile(self.outputs["bakery"]) as archive:
            self.assertIn("assets/campus/tag/plain.json", archive.namelist())
            self.assertNotIn("assets/campus/tag/sweet.json", archive.namelist())
        with self.report.open(encoding="utf-8") as report:
            self.assertEqual(["snacks", "bakery"], [r["pack"] for r in csv.DictReader(report)])
        backup = {p: p.read_bytes() for p in [*self.outputs.values(), self.report]}
        self.source["foods"][0]["name"] = "换过名字"
        (self.ink / "small.png").write_bytes(b"not a PNG")
        with self.assertRaisesRegex(ValueError, "lettering.png"):
            self.build(default_pack="snacks")
        for path, expected in backup.items():
            self.assertEqual(expected, path.read_bytes())

    def test_declared_packs_drive_order_without_losing_default_pack_tags(self):
        self.add_pack("bakery")
        self.source["packs"] = ["bakery", "snacks"]
        self.source["foods"][0]["pack"] = "snacks"
        self.source["foods"][1]["pack"] = "bakery"
        self.build(default_pack="snacks")
        with self.report.open(encoding="utf-8") as report:
            self.assertEqual(["bakery", "snacks"], [r["pack"] for r in csv.DictReader(report)])
        with ZipFile(self.outputs["snacks"]) as archive:
            self.assertIn("assets/campus/tag/plain.json", archive.namelist())

    def test_declared_packs_require_explicit_membership_and_matching_nonempty_groups(self):
        self.source["packs"] = ["snacks"]
        with self.assertRaisesRegex(ValueError, "waffle.*pack"):
            self.build(default_pack="snacks")
        for row in self.source["foods"]:
            row["pack"] = "snacks"
        self.source["packs"].append("bakery")
        with self.assertRaisesRegex(ValueError, "packs.*清单"):
            self.build()
        self.add_pack("bakery")
        with self.assertRaisesRegex(ValueError, "没有餐品.*bakery"):
            self.build()
        self.source["packs"].pop()
        with self.assertRaisesRegex(ValueError, "packs.*清单"):
            self.build()
        self.assertFalse(self.report.exists())

    def test_inventory_warns_without_changing_the_report_or_blocking_delivery(self):
        self.build()
        package = self.outputs["snacks"]
        expected = self.report.read_bytes()
        with ZipFile(package) as archive:
            entries = archive.infolist()
            # 仅替换共享文件的容量信息，仍从小包读取实际餐品和压缩大小。
            archive.getinfo("manifest.json").file_size += 96 * 1024 * 1024 - sum(e.file_size for e in entries)
        with patch.object(ZipFile, "infolist", return_value=entries), redirect_stderr(StringIO()) as log:
            collection.inventory(package, self.source["foods"], self.report, namespace="campus", pack_name="snacks")
        self.assertRegex(log.getvalue(), r"预警.*snacks\.sypack.*100663296 B")
        self.assertEqual(expected, self.report.read_bytes())

    def test_busy_target_rolls_back_replaced_and_new_outputs(self):
        self.add_pack("bakery")
        self.source["foods"][1]["pack"] = "bakery"
        self.build(default_pack="snacks")
        targets = [*self.outputs.values(), self.report]
        before = {p: p.read_bytes() for p in targets}
        self.source["foods"][0]["name"] = "新格子饼"
        self.source["foods"][1]["name"] = "新面包"
        replace = Path.replace
        for busy, fresh in ((targets[1], False), (self.report, False), (self.report, True)):
            with self.subTest(busy=busy, fresh=fresh):
                for path, data in before.items():
                    path.write_bytes(data)
                if fresh:
                    targets[0].unlink()

                def install(source, target):
                    if target == busy:
                        raise PermissionError("被占用")
                    return replace(source, target)

                with patch.object(Path, "replace", install), self.assertRaisesRegex(PermissionError, "被占用"):
                    self.build(default_pack="snacks")
                for path in targets:
                    if fresh and path == targets[0]:
                        self.assertFalse(path.exists())
                    else:
                        self.assertTrue(path.read_bytes() == before[path], path.name)

    def test_report_cannot_replace_sources_or_packages(self):
        for path in (self.catalog, self.manifests["snacks"], self.ink / "grid.png",
                     self.meshes / "grid.tray", self.outputs["snacks"]):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "输出"):
                self.report = path
                self.build()
        self.assertFalse(self.outputs["snacks"].exists())

    def test_rejects_invalid_catalog_before_interpreting_keys_as_paths(self):
        first = self.source["foods"][0]
        for field, value in (("id", "../escape"), ("model", "aux"), ("model", r"..\escape"),
                             ("id", "bun"), ("model", "small"), ("tags", ["unknown"]),
                             ("tags", None), ("tags", "plain"), ("pack", ["snacks"])):
            self.source["foods"][0] = {**first, field: value}
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                self.build()
        self.source["foods"][0] = first
        self.source["facets"]["../flavor"] = self.source["facets"].pop("flavor")
        with self.assertRaisesRegex(ValueError, "分栏 ID"):
            self.build()
        self.assertFalse(self.outputs["snacks"].exists())

    def test_rejects_ambiguous_or_incomplete_asset_bindings(self):
        self.source["facets"]["extra"] = {"name": "其它", "tags": {"sweet": "甜"}}
        with self.assertRaisesRegex(ValueError, "重复的标签"):
            self.build()
        self.source["facets"].pop("extra")
        (self.meshes / "small.tray").rename(self.meshes / "orphan.tray")
        with self.assertRaisesRegex(ValueError, "small.*orphan"):
            self.build()
        (self.meshes / "orphan.tray").rename(self.meshes / "small.tray")
        self.manifests["another"] = self.manifests.pop("snacks")
        self.outputs["another"] = self.outputs.pop("snacks")
        with self.assertRaisesRegex(ValueError, "清单 ID"):
            self.build()
        self.assertFalse(self.report.exists())
