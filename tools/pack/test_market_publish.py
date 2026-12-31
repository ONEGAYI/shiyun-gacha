"""从普通 sypack 到手机可验签的市场目录。"""
import base64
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

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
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
        self.key = ec.generate_private_key(ec.SECP256R1())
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
        return market.publish([pack], self.meta, self.out, self.key, **kwargs)

    def test_signature_covers_original_utf8_bytes_with_spki_identity(self):
        payload = {"namespace": "campus", "name": "校园食堂", "revision": 1, "foods": []}
        path = self.root / INDEX
        path.write_bytes(market.sign_index(payload, self.key))
        wire = json.loads(path.read_bytes())
        self.assertEqual({"format", "key", "signature", "payload"}, wire.keys())
        self.assertEqual(1, wire["format"])
        der = self.key.public_key().public_bytes(serialization.Encoding.DER,
                                                serialization.PublicFormat.SubjectPublicKeyInfo)
        self.assertEqual(der, base64.b64decode(wire["key"], validate=True))
        raw = base64.b64decode(wire["payload"], validate=True)
        self.assertEqual(payload, json.loads(raw.decode()))
        self.key.public_key().verify(base64.b64decode(wire["signature"], validate=True),
                                     raw, ec.ECDSA(hashes.SHA256()))
        self.assertEqual((payload, hashlib.sha256(der).hexdigest()), market.read_index(path))
        # 加空白不改变解析后的对象，但会改变签名覆盖的字节。
        wire["payload"] = base64.b64encode(raw + b" ").decode()
        path.write_text(json.dumps(wire), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "签名"):
            market.read_index(path)
        with self.assertRaisesRegex(ValueError, "P-256"):
            market.sign_index(payload, ec.generate_private_key(ec.SECP384R1()))

    def test_read_index_requires_the_same_canonical_base64_as_android(self):
        wire = json.loads(market.sign_index({"name": "校园"}, self.key))
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
        key = wire["key"]
        self.assertTrue(key.endswith("=="))
        # P-256 SPKI 的 91 字节 DER，末尾四个填充位须为零。
        wire["key"] = key[:-3] + alphabet[alphabet.index(key[-3]) + 1] + "=="
        path = self.root / INDEX
        path.write_text(json.dumps(wire), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Base64"):
            market.read_index(path)

    def test_publish_isolates_each_dish_and_produces_complete_flat_offline_zip(self):
        data = self.publish()
        self.assertEqual(data, market.read_index(self.out / INDEX)[0])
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
        # 原位重建自动校验上一份签名，并保留同版本同内容的签名和已经发布的绝对路径。
        self.publish(base_url="https://example.org/v2/")
        self.assertTrue(before == (self.out / OFFLINE).read_bytes())

    def test_publish_never_overwrites_the_source_even_if_named_like_a_dish(self):
        self.out.mkdir()
        pack = make_pack(self.out / "dish-burger-1.2.3.sypack", self.entries)
        original = pack.read_bytes()
        with self.assertRaisesRegex(ValueError, "覆盖"):
            market.publish([pack], self.meta, self.out, self.key)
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

    def test_revision_key_dish_or_fixed_preview_conflicts_do_not_replace_previous_results(self):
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
        first = self.key
        self.key = ec.generate_private_key(ec.SECP256R1())
        with self.assertRaisesRegex(ValueError, "密钥"):
            self.publish()
        self.key = first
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

    def test_explicit_newer_previous_and_old_work_folder_cannot_diverge_from_signed_result(self):
        self.publish(base_url="https://example.org/v1")
        old = self.out
        self.out = self.root / "另一次发布"
        self.meta["revision"] = 2
        current = self.publish(base_url="https://example.org/v2")
        previous = self.out / INDEX
        self.out = old
        result = self.publish(previous=previous, base_url="https://example.org/v2")
        self.assertEqual(current, result)
        self.assertEqual(market.read_index(old / INDEX)[0], result)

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
        market.publish([pack, labels], self.meta, self.out, self.key)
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
                market.publish([pack, labels], self.meta, self.out, self.key)
        with self.assertRaisesRegex(ValueError, "缺少标签"):
            market.publish([pack], self.meta, self.out, self.key)
        with self.assertRaisesRegex(ValueError, "重复餐品"):
            market.publish([pack, pack], self.meta, self.out, self.key)

    def test_metadata_must_list_each_source_dish_exactly_once(self):
        pack = make_pack(self.root / "menu.sypack", self.entries)
        for change in ({"namespace": "../campus"}, {"themes": {"全部": ["tea", "tea", "burger"]}},
                       {"themes": {"全部": ["tea"]}, "versions": {"tea": "1.0.0"}, "featured": []},
                       {"versions": {"tea": "1.0.0"}}, {"versions": {"tea": "1.0.0", "burger": "latest"}},
                       {"featured": ["missing"]}, {"featured": ["tea", "tea"]}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                market.publish([pack], self.meta | change, self.out, self.key)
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

    def test_cli_requires_a_key_or_explicit_demo_and_never_ships_private_material(self):
        meta = self.root / "market.json"
        meta.write_text(json.dumps(self.meta), encoding="utf-8-sig")
        source = make_pack(self.root / "校园 食堂.sypack", self.entries)

        def run(*args, out=self.out):
            return subprocess.run([sys.executable, "-B", "-X", "utf8", market.__file__, "--metadata", meta,
                                   "--out", out, *args, source], cwd=self.root, capture_output=True, encoding="utf-8")

        self.assertNotEqual(0, run().returncode)
        self.assertFalse(self.out.exists())
        demo = run("--demo")
        self.assertEqual(0, demo.returncode, demo.stderr)
        data, fingerprint = market.read_index(self.out / INDEX)
        self.assertIn(fingerprint, demo.stdout)
        self.assertIn("临时", demo.stdout)
        self.assertEqual({"market.json", source.name, self.out.name}, {p.name for p in self.root.iterdir()})
        self.assertEqual(6, len(list(self.out.iterdir())))
        for path in self.out.iterdir():
            self.assertNotIn(b"PRIVATE KEY", path.read_bytes())
        own = self.root / "私有.pem"
        own.write_bytes(self.key.private_bytes(serialization.Encoding.PEM,
                                               serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        self.assertNotEqual(0, run("--demo", "--key", own).returncode)
        release = self.root / "自有密钥"
        result = run("--key", own, out=release)
        self.assertEqual(0, result.returncode, result.stderr)
        actual, signer = market.read_index(release / INDEX)
        self.assertEqual(data, actual)
        self.assertNotEqual(fingerprint, signer)
        self.assertIn(signer, result.stdout)
        self.assertTrue(own.is_file())
        self.assertNotIn(b"PRIVATE KEY", (release / OFFLINE).read_bytes())
        meta.write_text('{"name":"重复字段",' + json.dumps(self.meta)[1:], encoding="utf-8")
        error = run("--key", own, out=release)
        self.assertNotEqual(0, error.returncode)
        self.assertIn("重复", error.stderr)
        self.assertNotIn("Traceback", error.stderr)


if __name__ == "__main__":
    unittest.main()
