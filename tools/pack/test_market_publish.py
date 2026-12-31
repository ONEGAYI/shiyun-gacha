"""从普通 sypack 到可直接阅读的市场目录。"""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

import market_publish as market
import sypack


INDEX = "shiyun-index.json"
OFFLINE = "shiyun-offline.zip"
NS = "assets/campus/"
BURGER = NS + "food/burger/"


def image(fmt="WEBP", size=(192, 152)):
    stream = BytesIO()
    Image.new("RGB", size, "#e17430").save(stream, fmt)
    return stream.getvalue()


def make_pack(path, entries):
    with ZipFile(path, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, json.dumps(data, ensure_ascii=False) if isinstance(data, dict) else data)
    return path


class PublishTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "交付 1"
        self.entries = {
            "manifest.json": {"format": 1, "id": "@campus/menu", "name": "食堂全餐", "version": "3.0.0",
                              "authors": ["学厨"], "license": "CC0"},
            "LICENSE": b"CC0",
            NS + "facet/method.json": {"name": "做法"},
            NS + "facet/color.json": {"name": "颜色"},
            NS + "tag/grill.json": {"name": "煎烤", "facet": "campus:facet/method"},
            NS + "tag/green.json": {"name": "绿色", "facet": "campus:facet/color"},
            BURGER + "food.json": {"name": "校园汉堡", "tags": ["campus:tag/grill"], "categories": ["主食"],
                                   "aliases": ["堡堡"], "description": "现煎的肉饼"},
            BURGER + "preview.webp": image(size=(600, 400)),
            BURGER + "lettering.png": image("PNG"),
            NS + "food/tea/food.json": {"name": "龙井", "tags": ["campus:tag/green"]},
            NS + "food/tea/preview.webp": image(),
        }
        self.meta = {"namespace": "campus", "name": "校园食堂", "author": "学厨", "license": "CC0",
                     "description": "", "homepage": "https://example.org/campus", "revision": 1,
                     "themes": {"饮料": ["tea"], "午餐": ["burger"]}, "featured": ["burger"],
                     "versions": {"burger": "1.2.3", "tea": "1.0.0"}}

    def publish(self, **kwargs):
        pack = make_pack(self.root / "整包.sypack", self.entries)
        return market.publish([pack], self.meta, self.out, **kwargs)

    def test_catalog_is_standalone_utf8_json_with_an_explicit_version(self):
        data = self.publish()
        path = self.out / INDEX
        self.assertEqual({"format": 2, **data}, json.loads(path.read_text(encoding="utf-8")))
        self.assertEqual(data, market.read_index(path))
        self.assertIn("校园食堂", path.read_text(encoding="utf-8"))

    def test_bad_wire_format_duplicates_and_oversize_are_rejected(self):
        data = self.publish()
        path = self.out / INDEX
        for bad in ({"format": 1, **data}, {"format": True, **data},
                    {"format": 2, **data, "extra": True}, data):
            path.write_text(json.dumps(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                market.read_index(path)
        path.write_text('{"format":2,"format":2,' + json.dumps(data)[1:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "重复"):
            market.read_index(path)
        path.write_bytes(b" " * (market.MAX_INDEX + 1))
        with self.assertRaisesRegex(ValueError, "2 MiB"):
            market.read_index(path)

    def test_publish_isolates_each_dish_and_produces_complete_flat_offline_zip(self):
        data = self.publish()
        self.assertEqual(data, market.read_index(self.out / INDEX))
        for field in ("namespace", "name", "author", "license", "description", "homepage", "revision"):
            self.assertEqual(self.meta[field], data[field])
        tea, burger = data["foods"]
        self.assertEqual(("campus:food/tea", False, ["绿色"], [], [], ""),
                         (tea["id"], tea["featured"], tea["tags"], tea["aliases"], tea["categories"], tea["description"]))
        dish = self.out / "dish-burger-1.2.3.sypack"
        thumb = self.out / "thumb-burger.webp"
        self.assertEqual({
            "id": "campus:food/burger", "packId": "@campus/food-burger", "name": "校园汉堡",
            "version": "1.2.3", "theme": "午餐", "featured": True, "minFormat": 1, "tags": ["煎烤"],
            "categories": ["主食"], "aliases": ["堡堡"], "description": "现煎的肉饼",
            "bytes": dish.stat().st_size, "url": dish.name, "sha256": hashlib.sha256(dish.read_bytes()).hexdigest(),
            "preview": thumb.name, "previewSha256": hashlib.sha256(thumb.read_bytes()).hexdigest(),
        }, burger)
        with Image.open(thumb) as preview:
            self.assertEqual("WEBP", preview.format)
            self.assertLessEqual(max(preview.size), 256)
        manifest = sypack.validate(dish)
        self.assertEqual(("@campus/food-burger", "1.2.3", "校园汉堡", ["学厨"], "CC0"),
                         tuple(manifest[k] for k in ("id", "version", "name", "authors", "license")))
        with ZipFile(dish) as pack, ZipFile(self.root / "整包.sypack") as original:
            kept = ["LICENSE", NS + "facet/method.json", NS + "tag/grill.json",
                    BURGER + "food.json", BURGER + "preview.webp", BURGER + "lettering.png"]
            self.assertCountEqual(["manifest.json", *kept], pack.namelist())
            for name in kept:
                self.assertEqual(original.read(name), pack.read(name))
        expected = [INDEX, dish.name, thumb.name, "dish-tea-1.0.0.sypack", "thumb-tea.webp"]
        self.assertCountEqual([*expected, OFFLINE], [p.name for p in self.out.iterdir()])
        with ZipFile(self.out / OFFLINE) as offline:
            self.assertCountEqual(expected, offline.namelist())
            self.assertEqual(INDEX, offline.namelist()[0])
            for name in expected:
                self.assertEqual((self.out / name).read_bytes(), offline.read(name))

    def test_payload_catches_identity_type_url_and_mobile_limit_errors(self):
        good = self.publish()
        tea, burger = good["foods"]
        market.validate_payload(good)
        market.validate_payload(dict(good, homepage="", revision=2**63 - 1))
        for change in ({"revision": True}, {"revision": 0}, {"revision": 2**63}, {"foods": []},
                       {"foods": [tea, tea]}, {"license": " "}, {"author": "校\n园"}, {"name": None},
                       {"description": "😀" * 2049}, {"homepage": "http://school.org"}, {"homepage": 0}):
            with self.subTest(change=tuple(change)), self.assertRaises(ValueError):
                market.validate_payload(good | change)
        for change in ({"id": "shiyun:food/tea"}, {"packId": "@campus/food-burger"}, {"name": " "},
                       {"version": "1.0.00"}, {"theme": 7}, {"tags": [""]}, {"aliases": ["茶"] * 513},
                       {"categories": "饮品"}, {"bytes": True}, {"bytes": 128 * 1024**2 + 1}, {"minFormat": 0},
                       {"featured": 1}, {"preview": "thumb-burger.webp"}, {"previewSha256": "A" * 64},
                       {"sha256": "a" * 63}, {"description": "一" * 4097}, {"url": "dish-tea-1.1.0.sypack"}):
            with self.subTest(change=tuple(change)), self.assertRaises(ValueError):
                market.validate_payload(dict(good, foods=[tea | change, burger]))
        for base in ("../", "/a/", "http://example.org/", "https://user@example.org/", "https://127.0.0.1/",
                     "https://example.org:80/", "https://example.org/LaTest/", "https://example.org/../",
                     "https://example.org//", "https://example.org/%20/", "https://example.org/x?q=/"):
            with self.subTest(base=base), self.assertRaises(ValueError):
                market.validate_payload(dict(good, foods=[tea | {"url": base + tea["url"]}]))

    def test_update_keeps_unchanged_published_urls_and_carries_all_files_offline(self):
        first = self.publish(base_url="https://example.org/v1")
        old = self.out
        self.out = self.root / "新版"
        self.meta["revision"] = 2
        self.meta["featured"] = ["tea"]
        self.meta["themes"] = {"茶水": ["tea"], "午餐": ["burger"]}
        self.meta["versions"]["burger"] = "1.2.4"
        self.entries["manifest.json"]["version"] = "3.0.1"
        self.entries[BURGER + "lettering.png"] = image("PNG", (72, 60))
        second = self.publish(base_url="https://example.org/v2/", previous=old / INDEX)
        tea, burger = second["foods"]
        self.assertEqual(first["foods"][0] | {"theme": "茶水", "featured": True}, tea)
        self.assertEqual("https://example.org/v1/dish-tea-1.0.0.sypack", tea["url"])
        self.assertEqual("https://example.org/v2/dish-burger-1.2.4.sypack", burger["url"])
        self.assertEqual("https://example.org/v1/thumb-burger.webp", burger["preview"])
        before = (self.out / OFFLINE).read_bytes()
        with ZipFile(self.out / OFFLINE) as zip_file:
            self.assertEqual((old / "dish-tea-1.0.0.sypack").read_bytes(), zip_file.read("dish-tea-1.0.0.sypack"))
            self.assertIn("dish-burger-1.2.4.sypack", zip_file.namelist())
            self.assertNotIn("dish-burger-1.2.3.sypack", zip_file.namelist())
        # 原位重建保留同版本的目录字节和已经发布的绝对路径。
        self.publish(base_url="https://example.org/v2/")
        self.assertTrue(before == (self.out / OFFLINE).read_bytes())

    def test_publish_never_overwrites_the_source_even_if_named_like_a_dish(self):
        self.out.mkdir()
        pack = make_pack(self.out / "dish-burger-1.2.3.sypack", self.entries)
        original = pack.read_bytes()
        with self.assertRaisesRegex(ValueError, "覆盖"):
            market.publish([pack], self.meta, self.out)
        self.assertTrue(original == pack.read_bytes())
        self.assertEqual([pack], list(self.out.iterdir()))

    def test_existing_versioned_attachment_is_immutable_even_if_not_in_previous_catalog(self):
        self.out.mkdir()
        old = self.out / "dish-burger-1.2.3.sypack"
        old.write_bytes(b"already published")
        with self.assertRaisesRegex(ValueError, "同名"):
            self.publish()
        self.assertEqual(b"already published", old.read_bytes())
        self.assertEqual([old], list(self.out.iterdir()))

    def test_revision_namespace_dish_or_fixed_preview_conflicts_do_not_replace_previous_results(self):
        self.meta["revision"] = 7
        self.publish(base_url="https://example.org/v7")
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.meta["revision"] = 6
        with self.assertRaisesRegex(ValueError, "revision"):
            self.publish()
        self.meta.update(revision=7, name="校园二食堂")
        with self.assertRaisesRegex(ValueError, "revision"):
            self.publish()
        self.meta["revision"] = 8
        other = self.root / "other.json"
        other.write_bytes(before[INDEX].replace(b"campus", b"remote"))
        with self.assertRaisesRegex(ValueError, "命名空间"):
            self.publish(previous=other)
        self.entries[BURGER + "preview.webp"] = image(size=(76, 123))
        with self.assertRaisesRegex(ValueError, "同版本"):
            self.publish()
        self.meta["versions"]["burger"] = "1.1.10"
        with self.assertRaisesRegex(ValueError, "版本不能倒退"):
            self.publish()
        self.meta["versions"]["burger"] = "1.2.10"
        with self.assertRaisesRegex(ValueError, "固定"):
            self.publish(base_url="https://example.org/v7")
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_explicit_newer_previous_and_old_work_folder_cannot_diverge_from_published_result(self):
        self.publish(base_url="https://example.org/v1")
        old = self.out
        self.out = self.root / "另一次发布"
        self.meta["revision"] = 2
        current = self.publish(base_url="https://example.org/v2")
        previous = self.out / INDEX
        self.out = old
        result = self.publish(previous=previous, base_url="https://example.org/v2")
        self.assertEqual(current, result)
        self.assertEqual(market.read_index(old / INDEX), result)

    def test_textured_models_keep_only_their_own_layout_and_texture_data(self):
        vertices = b"".join(struct.pack("<14f", x, 0., .5 if x else -.5, 0, 1, 0,
                                        1, .9, .8, .3, .88, 0, x + .5, .6) for x in (-.5, 0., .5))
        points = struct.pack("<4sIII", b"TR02", 3, 3, 1) + vertices + struct.pack("<3I", 0, 1, 2)
        layouts = {}
        for slug, layout in (("tea", "cup-v1"), ("burger", "bun-v2")):
            root = NS + "food/" + slug + "/"
            slot = struct.pack("<IBBB", 3, 4, len(layout), 1) + b"skin" + layout.encode()
            self.entries[root + "model.tray"] = points + slot
            texture = root + "textures/skin.png"
            self.entries[texture] = image("PNG", (16, 16))
            layouts[texture] = layout
        self.entries["manifest.json"]["textureLayouts"] = layouts
        self.publish()
        target = self.out / "dish-burger-1.2.3.sypack"
        manifest, warnings = sypack.check_layouts(target, None)
        self.assertEqual([], warnings)
        self.assertEqual({BURGER + "textures/skin.png": "bun-v2"}, manifest["textureLayouts"])
        with ZipFile(target) as pack:
            for name in ("model.tray", "textures/skin.png"):
                self.assertEqual(self.entries[BURGER + name], pack.read(BURGER + name))
            self.assertFalse(any("food/tea/" in name for name in pack.namelist()))

    def test_cross_pack_definitions_must_be_complete_and_have_a_single_owner(self):
        defs = {"manifest.json": self.entries["manifest.json"] | {"id": "@campus/labels"}}
        for name in (NS + "tag/grill.json", NS + "facet/method.json"):
            defs[name] = self.entries.pop(name)
        pack = make_pack(self.root / "food.sypack", self.entries)
        labels = make_pack(self.root / "labels.sypack", defs)
        market.publish([pack, labels], self.meta, self.out)
        with ZipFile(self.out / "dish-burger-1.2.3.sypack") as bundle:
            self.assertIn(NS + "tag/grill.json", bundle.namelist())
            self.assertIn(NS + "facet/method.json", bundle.namelist())
        for extra, reason in (
                ({NS + "tag/green.json": {"name": "绿", "facet": "campus:facet/color"}}, "冲突"),
                ({"manifest.json": defs["manifest.json"] | {"id": "@other/labels"}}, "campus"),
                ({"manifest.json": defs["manifest.json"] | {"dependencies": {"@campus/menu": "1.0.0"}}}, "依赖"),
                ({NS + "bindings/other.json": {"campus:tag/grill": ["shiyun:food/burger"]}}, "bindings"),
                ({"assets/other/facet/a.json": {"name": "重量"}}, "other")):
            make_pack(labels, defs | extra)
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                market.publish([pack, labels], self.meta, self.out)
        with self.assertRaisesRegex(ValueError, "缺少标签"):
            market.publish([pack], self.meta, self.out)
        with self.assertRaisesRegex(ValueError, "重复餐品"):
            market.publish([pack, pack], self.meta, self.out)

    def test_metadata_must_list_each_source_dish_exactly_once(self):
        pack = make_pack(self.root / "menu.sypack", self.entries)
        for change in ({"namespace": "../campus"}, {"themes": {"全部": ["tea", "tea", "burger"]}},
                       {"themes": {"全部": ["tea"]}, "versions": {"tea": "1.0.0"}, "featured": []},
                       {"versions": {"tea": "1.0.0"}}, {"versions": {"tea": "1.0.0", "burger": "latest"}},
                       {"featured": ["missing"]}, {"featured": ["tea", "tea"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                market.publish([pack], self.meta | change, self.out)
        with self.assertRaisesRegex(ValueError, "latest"):
            self.publish(base_url="https://example.org/releases/latest")
        del self.entries[BURGER + "preview.webp"]
        with self.assertRaisesRegex(ValueError, "preview.webp"):
            self.publish()
        self.assertFalse((self.out / INDEX).exists())

    def test_late_failure_rolls_back_existing_and_new_files(self):
        self.publish()
        before = {p.name: p.read_bytes() for p in self.out.iterdir()}
        self.meta["revision"] += 1
        self.meta["versions"]["burger"] = "1.2.4"
        self.entries[BURGER + "preview.webp"] = image(size=(300, 300))
        replace = Path.replace

        def commit(source, target):
            if target == self.out / INDEX:
                raise PermissionError("索引占用")
            return replace(source, target)

        with patch.object(Path, "replace", commit), self.assertRaisesRegex(PermissionError, "索引占用"):
            self.publish()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.out.iterdir()})

    def test_cli_publishes_without_credentials(self):
        meta = self.root / "market.json"
        meta.write_text(json.dumps(self.meta), encoding="utf-8-sig")
        source = make_pack(self.root / "校园 食堂.sypack", self.entries)

        def run(*args, out=self.out):
            return subprocess.run([sys.executable, "-B", "-X", "utf8", market.__file__, "--metadata", meta,
                                   "--out", out, *args, source], cwd=self.root, capture_output=True, encoding="utf-8")

        result = run()
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual("campus", market.read_index(self.out / INDEX)["namespace"])
        self.assertEqual({"market.json", source.name, self.out.name}, {p.name for p in self.root.iterdir()})
        self.assertEqual(6, len(list(self.out.iterdir())))
        for path in self.out.iterdir():
            self.assertNotIn(b"PRIVATE KEY", path.read_bytes())
        meta.write_text('{"name":"重复字段",' + json.dumps(self.meta)[1:], encoding="utf-8")
        error = run()
        self.assertNotEqual(0, error.returncode)
        self.assertIn("重复", error.stderr)
        self.assertNotIn("Traceback", error.stderr)


if __name__ == "__main__":
    unittest.main()
