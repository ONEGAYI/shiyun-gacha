"""用微型成品跑应用侧交接，不读官方原件、真实发布目录或本仓的锁。"""
from contextlib import redirect_stdout
import hashlib
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image

import collection
import official
from pack_list import pack_keys


def picture(fmt):
    stream = BytesIO()
    Image.new("RGB", (192, 152), "red").save(stream, fmt)
    return stream.getvalue()


def model(faces=1):
    xyz = [(-.5, 0, -.5), (0, 0, .5), (.5, 0, -.5)]
    points = b"".join(struct.pack("<14f", *p, 0, 1, 0, 1, .7, .3, .5, 1, 0, -1, 0) for p in xyz)
    return struct.pack("<4sIII", b"TR01", 3, 3 * faces, 0) + points + struct.pack("<3I", 0, 1, 2) * faces


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def quality(key):
    return {"model": key, "level": 3, "rejected": [],
            "metrics": {"psnr_db": 40, "color_gt8": .03, "silhouette": .002, "patch_mae": 12}}


def make_release(release, keys, foods=None):
    """供交接与 Gradle 回归共用。每包一道菜，按声明顺序写报表，不清空原目录。"""
    release.mkdir(parents=True, exist_ok=True)
    keys = list(keys)
    if foods is None:
        foods = [{"id": f"dish{i}", "model": f"tray{i}", "name": f"小菜{i}", "categories": ["小菜"],
                  "tags": ["plain"], "pack": key} for i, key in enumerate(keys)]
    catalog = {"packs": keys, "facets": {"flavor": {"name": "口味", "tags": {"plain": "原味"}}},
               "foods": foods}
    write(release / "catalog.json", catalog)
    rows = {row["pack"]: row for row in foods}
    write(release / "plates.json", [quality(r["model"]) for r in foods if r["model"] != "braise"])
    write(release / "bowl.json", [quality("braise") for r in foods if r["model"] == "braise"])
    for i, name in enumerate(pack_keys(catalog)):
        row = rows[name]
        prefix = "assets/shiyun/food/" + row["id"] + "/"
        package = release / (name + ".sypack")
        with ZipFile(package, "w") as out:
            out.writestr("manifest.json", json.dumps({"format": 1, "name": name, "id": "@shiyun/" + name,
                                                     "authors": ["作者"], "version": "1.0.0"}))
            food = {key: row[key] for key in ("name", "categories", "aliases", "description") if key in row}
            out.writestr(prefix + "food.json", json.dumps(dict(food, tags=["shiyun:tag/plain"])))
            out.writestr(prefix + "model.tray", model())
            out.writestr(prefix + "preview.webp", picture("WEBP"))
            out.writestr(prefix + "lettering.png", picture("PNG"))
            out.writestr("assets/shiyun/facet/flavor.json", '{"name":"口味"}')
            out.writestr("assets/shiyun/tag/plain.json", '{"name":"原味","facet":"shiyun:facet/flavor"}')
        collection.inventory(package, [row], release / "catalog.csv", namespace="shiyun",
                             pack_name=name, append=i != 0)
    return catalog


class OfficialTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.release = self.root / "本地 成品"
        self.build = self.root / "app/build"
        self.receipt = self.build / "intermediates/official-packs.json"
        self.lock = self.root / "art/official.lock.json"
        self.lock.parent.mkdir()
        self.packs = ("base", "drinks-soups", "western")
        self.reports = ("catalog.csv", "plates.json", "bowl.json")
        self.outputs = [self.build / "packs" / (k + ".sypack") for k in self.packs]
        self.outputs.extend(self.build / "reports/base-pack" / k for k in self.reports)
        self.catalog = make_release(self.release, self.packs, [
            {"id": "braise", "model": "braise", "name": "饭", "categories": ["主食"], "tags": ["plain"],
             "pack": "base"},
            {"id": "water", "model": "cup", "name": "水", "categories": ["饮品"], "tags": ["plain"],
             "pack": "drinks-soups"},
            {"id": "toast", "model": "toast", "name": "吐司", "categories": ["面包"], "tags": ["plain"],
             "aliases": ["面包片"], "description": "现烤", "pack": "western"},
        ])

    def change_last_pack(self, path, data):
        package = self.release / "western.sypack"
        with ZipFile(package) as pack:
            entries = {p: pack.read(p) for p in pack.namelist()}
        with ZipFile(package, "w") as pack:
            for key, value in entries.items():
                if key != path:
                    pack.writestr(key, value)
                elif data is not None:
                    pack.writestr(key, data)

    def test_catalog_order_drives_inventory_and_install_even_when_food_and_lock_key_order_differ(self):
        self.catalog["packs"] = ["western", "base", "night-bites", "drinks-soups"]
        self.catalog["foods"][0]["pack"] = "night-bites"
        self.catalog["foods"].append({"id": "rice", "model": "rice", "name": "白饭", "categories": ["主食"],
                                      "tags": ["plain"], "pack": "base"})
        make_release(self.release, self.catalog["packs"], self.catalog["foods"])
        official.pin(self.release, self.lock)
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual(self.catalog, lock["catalog"])
        self.assertEqual(self.catalog["packs"], list(lock["packs"]))
        lock["packs"] = dict(reversed(lock["packs"].items()))
        write(self.lock, lock)
        official.prepare(self.release, self.build, self.lock)
        self.assertEqual({"base.sypack", "drinks-soups.sypack", "western.sypack", "night-bites.sypack"},
                         {p.name for p in (self.build / "packs").iterdir()})
        self.assertEqual((self.release / "night-bites.sypack").read_bytes(),
                         (self.build / "packs/night-bites.sypack").read_bytes())
        self.catalog["packs"].reverse()
        write(self.release / "catalog.json", self.catalog)
        with self.assertRaisesRegex(ValueError, "catalog.csv"):
            official.pin(self.release, self.lock)

    def test_only_prepare_replays_a_matching_pre_list_snapshot(self):
        # 旧快照的包序只保存在 CSV 里，不是餐品顺序、字母序或锁的对象键顺序。
        self.catalog["foods"][1]["pack"] = "drinks-old"
        self.catalog["packs"] = ["drinks-old", "base", "western"]
        make_release(self.release, self.catalog["packs"], self.catalog["foods"])
        official.pin(self.release, self.lock)
        locked = json.loads(self.lock.read_bytes())
        del locked["catalog"]["packs"]
        del locked["catalog"]["foods"][0]["pack"]
        locked["packs"] = dict(reversed(locked["packs"].items()))
        write(self.lock, locked)
        previous = self.lock.read_bytes()
        with self.assertRaises(ValueError):
            official.prepare(self.release, self.build, self.lock)
        write(self.release / "catalog.json", locked["catalog"])
        with self.assertRaisesRegex(ValueError, "packs"):
            official.pin(self.release, self.lock)
        official.prepare(self.release, self.build, self.lock)
        self.assertEqual(previous, self.lock.read_bytes())
        self.assertEqual({"base.sypack", "drinks-old.sypack", "western.sypack"},
                         {p.name for p in (self.build / "packs").iterdir()})
        report = self.release / "catalog.csv"
        report.write_bytes(report.read_bytes().replace(b"TR01", b"TR02"))
        with self.assertRaisesRegex(ValueError, "catalog.csv"):
            official.prepare(self.release, self.build, self.lock)
        locked["reports"]["catalog.csv"] = hashlib.sha256(report.read_bytes()).hexdigest()
        write(self.lock, locked)
        with self.assertRaisesRegex(ValueError, "实测"):
            official.prepare(self.release, self.build, self.lock)

    def test_prepare_checks_lock_keys_before_accessing_archives(self):
        official.pin(self.release, self.lock)
        raw = self.lock.read_bytes()
        (self.release / "base.sypack").unlink()
        for bad in (None, [], ["base", "base"], ["../escape"], ["base"], [*self.packs, "unknown"]):
            lock = json.loads(raw)
            lock["catalog"]["packs"] = bad
            write(self.lock, lock)
            with self.subTest(packs=bad), self.assertRaisesRegex(ValueError, "packs"):
                official.prepare(self.release, self.build, self.lock)
        self.lock.write_bytes(raw.replace(b'"packs": {', b'"packs": {}, "packs": {', 1))
        with self.assertRaisesRegex(ValueError, "重复"):
            official.prepare(self.release, self.build, self.lock)
        self.assertFalse(any(p.exists() for p in self.outputs))

    def test_pin_requires_explicit_unique_assignments_and_nonempty_declared_packs(self):
        self.lock.write_bytes(b"previous")
        catalog = self.release / "catalog.json"
        for field, value, error in (("pack", None, "pack"), ("pack", "absent", "未知"),
                                    ("model", "toast", "唯一"), ("id", "toast", "唯一"),
                                    ("tags", ["bitter"], "标签")):
            data = json.loads(json.dumps(self.catalog))
            row = data["foods"][0]
            if value is None:
                del row[field]
            else:
                row[field] = value
            write(catalog, data)
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, error):
                official.pin(self.release, self.lock)
        for key, error in (("base", "重复"), ("empty", "没有餐品"), ("../other", "无效")):
            write(catalog, dict(self.catalog, packs=[*self.packs, key]))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, error):
                official.pin(self.release, self.lock)
        self.assertEqual(b"previous", self.lock.read_bytes())

    def test_invalid_receipt_cannot_retire_files_outside_packs(self):
        official.pin(self.release, self.lock)
        self.receipt.parent.mkdir(parents=True)
        private = self.build / "private.sypack"
        private.write_bytes((self.release / "base.sypack").read_bytes())
        digest = json.loads(self.lock.read_bytes())["packs"]["base"]["sha256"]
        write(self.receipt, {"../private": digest})
        with self.assertRaises(ValueError):
            official.prepare(self.release, self.build, self.lock)
        self.assertEqual((self.release / "base.sypack").read_bytes(), private.read_bytes())
        self.assertFalse(any(p.exists() for p in self.outputs))

    def test_shrink_retires_only_unmodified_managed_packs_and_rolls_back_the_whole_batch(self):
        official.pin(self.release, self.lock)
        official.prepare(self.release, self.build, self.lock)
        packs = self.build / "packs"
        (packs / "other.sypack").write_bytes(b"private")
        (packs / "western.sypack").write_bytes(b"user replacement")

        def installed():
            return {p: p.read_bytes() for p in self.build.rglob("*") if p.is_file()}

        previous = installed()
        make_release(self.release, ["night-bites", "base"])
        official.pin(self.release, self.lock)
        old = packs / "drinks-soups.sypack"
        replace = Path.replace

        def busy(source, target):
            if target == self.receipt:
                self.assertFalse(old.exists())
                raise PermissionError("交接记录被占用")
            return replace(source, target)

        with patch.object(Path, "replace", busy), self.assertRaisesRegex(PermissionError, "交接记录"):
            official.prepare(self.release, self.build, self.lock)
        self.assertEqual(previous, installed())
        official.prepare(self.release, self.build, self.lock)
        self.assertEqual({"night-bites.sypack", "base.sypack", "other.sypack", "western.sypack"},
                         {p.name for p in packs.iterdir()})
        self.assertEqual(b"private", (packs / "other.sypack").read_bytes())
        self.assertEqual(b"user replacement", (packs / "western.sypack").read_bytes())
        self.assertTrue((self.release / old.name).is_file())

    def test_cli_pins_portable_lock_and_only_installs_verified_files(self):
        # 在独立目录启动，避免意外改写正式锁；相对目录按脚本定位而非当前工作目录。
        tools = Path(__file__).resolve().parents[1]
        for module in ("pack/official.py", "pack/pack_list.py", "pack/sypack.py", "pack/tray_model.py",
                       "pack/collection.py", "pack/food_cost.py", "pack/handoff.py", "breakfast/tray_quality.py"):
            dest = self.root / "tools" / module
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(tools / module, dest)

        def cli(*args):
            return subprocess.run([sys.executable, "-B", self.root / "tools/pack/official.py", *args],
                                  cwd=self.build.parent, capture_output=True, text=True, encoding="utf-8",
                                  env=dict(os.environ, PYTHONUTF8="1"))

        self.build.parent.mkdir()
        result = cli("pin", self.release)
        self.assertEqual(0, result.returncode, result.stderr)
        raw = self.lock.read_bytes()
        lock = json.loads(raw)
        self.assertEqual(1, lock["format"])
        self.assertEqual(self.catalog, lock["catalog"])
        self.assertEqual(set(self.packs), set(lock["packs"]))
        for name in self.packs:
            package = self.release / (name + ".sypack")
            with ZipFile(package) as pack:
                self.assertEqual(json.loads(pack.read("manifest.json")), lock["packs"][name]["manifest"])
            self.assertEqual(hashlib.sha256(package.read_bytes()).hexdigest(), lock["packs"][name]["sha256"])
        self.assertEqual({p: hashlib.sha256((self.release / p).read_bytes()).hexdigest()
                          for p in self.reports}, lock["reports"])

        result = cli("prepare", self.release, self.build)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual({*self.outputs, self.receipt}, {p for p in self.build.rglob("*") if p.is_file()})
        for output in self.outputs:
            self.assertEqual((self.release / output.name).read_bytes(), output.read_bytes())
        self.assertEqual(raw, self.lock.read_bytes())
        (self.release / "western.sypack").unlink()
        result = cli("prepare", self.release, self.build)
        self.assertNotEqual(0, result.returncode)
        for hint in ("western.sypack", "build/release", "SHIYUN_OFFICIAL"):
            self.assertIn(hint, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_pin_rejects_partial_or_wrong_content_before_updating_lock(self):
        self.lock.write_bytes(b"previous")
        package = self.release / "western.sypack"
        original = package.read_bytes()
        prefix = "assets/shiyun/food/toast/"
        for path, data, reason in (
            ("manifest.json", None, "manifest.json"),
            ("manifest.json", b'{"name":"a","id":"@shiyun/base","format":1,"version":"1.0.0","authors":["a"]}', "ID"),
            (prefix + "food.json", None, "food.json"),
            (prefix + "food.json", b'{"name":"stale"}', "food.json"),
            (prefix + "model.tray", None, "model.tray"),
            (prefix + "model.tray", b"broken", "model.tray"),
            (prefix + "model.tray", model(50001), "50000"),
            (prefix + "lettering.png", None, "lettering.png"),
            (prefix + "preview.webp", None, "preview.webp"),
            ("assets/shiyun/tag/plain.json", None, "plain.json"),
            ("assets/shiyun/facet/flavor.json", b'{"name":"other"}', "flavor.json"),
        ):
            with self.subTest(path=path, reason=reason):
                package.write_bytes(original)
                self.change_last_pack(path, data)
                with self.assertRaisesRegex(ValueError, reason):
                    official.pin(self.release, self.lock)
                self.assertEqual(b"previous", self.lock.read_bytes())

    def test_pin_verifies_full_inventory_and_every_quality_result(self):
        plates = self.release / "plates.json"
        original = plates.read_bytes()
        bad = quality("toast")
        bad["metrics"]["patch_mae"] = 12.01
        for rows in ([quality("cup")], [quality("cup"), quality("cup")], [quality("cup"), bad]):
            write(plates, rows)
            with self.subTest(rows=rows), self.assertRaisesRegex(ValueError, "plates.json"):
                official.pin(self.release, self.lock)
        plates.write_bytes(original)
        report = self.release / "catalog.csv"
        report.write_bytes(report.read_bytes().replace(b"TR01", b"TR02"))
        with self.assertRaisesRegex(ValueError, "catalog.csv"):
            official.pin(self.release, self.lock)
        self.assertFalse(self.lock.exists())

    def test_only_pin_needs_optional_legacy_inputs_and_records_paths_relative_to_legacy(self):
        # 红烧肉饭换包后仍走独立审片的旧路径，按新归属比对模型和题字。
        self.catalog["packs"][0] = self.catalog["foods"][0]["pack"] = "night-bites"
        make_release(self.release, self.catalog["packs"], self.catalog["foods"])
        (self.release / "base.sypack").unlink()
        legacy = self.release / "legacy"
        files = {"dinner-bowl/assets/feast/mesh/braise.tray": model(),
                 "dinner-bowl/assets/feast/ink/braise.png": picture("PNG"),
                 "dinner-bowl/assets/feast/catalog/braise.png": picture("PNG")}
        for key in ("cup", "toast"):
            files[f"feast-trays/assets/feast/mesh/{key}.tray"] = model()
            files[f"feast-signs/assets/feast/ink/{key}.png"] = picture("PNG")
        for key, data in files.items():
            path = legacy / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        official.pin(self.release, self.lock)
        lock = json.loads(self.lock.read_bytes())
        self.assertEqual({p: hashlib.sha256(data).hexdigest() for p, data in files.items()}, lock["legacy"])
        source = legacy / "feast-trays/assets/feast/mesh/cup.tray"
        source.write_bytes(model(2))
        with self.assertRaisesRegex(ValueError, "cup.tray"):
            official.pin(self.release, self.lock)
        source.unlink()
        with self.assertRaisesRegex(ValueError, "cup.tray"):
            official.pin(self.release, self.lock)
        legacy.rename(self.root / "only-for-screening")
        # 旧审片摘要的条目数可超过资源包 JSON 的 128 键限制。
        lock["legacy"].update({f"feast-signs/assets/feast/ink/{i}.png": "0" * 64 for i in range(148)})
        write(self.lock, lock)
        official.prepare(self.release, self.build, self.lock)

    def test_locked_manifest_format_requires_integer_not_boolean(self):
        official.pin(self.release, self.lock)
        lock = json.loads(self.lock.read_bytes())
        lock["packs"]["base"]["manifest"]["format"] = True
        write(self.lock, lock)
        with self.assertRaisesRegex(ValueError, "清单|format"):
            official.prepare(self.release, self.build, self.lock)
        self.assertFalse(any(p.exists() for p in self.outputs))

    def test_prepare_rejects_changed_lock_or_valid_but_unpinned_files_without_partial_update(self):
        official.pin(self.release, self.lock)
        raw = self.lock.read_bytes()
        other = self.build / "packs/other.sypack"
        for path in [*self.outputs, other]:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"old")
        for field in ("format", "manifest", "sha256", "catalog", "reports"):
            lock = json.loads(raw)
            if field in ("manifest", "sha256"):
                lock["packs"]["western"][field] = {} if field == "manifest" else "0" * 64
            else:
                lock[field] = True if field == "format" else {}
            write(self.lock, lock)
            with self.subTest(field=field), self.assertRaises(ValueError):
                official.prepare(self.release, self.build, self.lock)
        self.lock.write_bytes(raw)
        bowl = self.release / "bowl.json"
        previous = bowl.read_bytes()
        changed = quality("braise")
        changed["metrics"]["psnr_db"] = 41
        write(bowl, [changed])
        with self.assertRaisesRegex(ValueError, "bowl.json"):
            official.prepare(self.release, self.build, self.lock)
        bowl.write_bytes(previous)
        package = self.release / "western.sypack"
        original = package.read_bytes()
        with ZipFile(package) as pack:
            manifest = json.loads(pack.read("manifest.json"))
        self.change_last_pack("manifest.json", json.dumps(dict(manifest, version="1.0.1")))
        with self.assertRaisesRegex(ValueError, "版本"):
            official.prepare(self.release, self.build, self.lock)
        # 同版同大小的合法 ZIP，只有本地头时间变化，不能只核对清单和 CSV。
        modified = bytearray(original)
        modified[10] ^= 1
        package.write_bytes(modified)
        with self.assertRaisesRegex(ValueError, "western.sypack"):
            official.prepare(self.release, self.build, self.lock)
        for path in [*self.outputs, other]:
            self.assertEqual(b"old", path.read_bytes())
        self.assertEqual(raw, self.lock.read_bytes())
        package.write_bytes(original)
        official.prepare(self.release, self.build, self.lock)
        self.assertEqual(b"old", other.read_bytes())

    def test_pin_and_install_replace_lock_packs_and_reports_in_place(self):
        destinations = [self.lock, *self.outputs, self.receipt]
        replace = Path.replace
        installed = []

        def install(source, target):
            if target in destinations:
                installed.append((target, source.parent))
            return replace(source, target)

        with patch.object(Path, "replace", install):
            official.pin(self.release, self.lock)
            official.prepare(self.release, self.build, self.lock)
        self.assertEqual([(p, p.parent) for p in destinations], installed)

    def test_installation_failure_restores_old_packs_and_reports(self):
        official.pin(self.release, self.lock)
        for path in self.outputs:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"old")
        replace = Path.replace

        def fail(source, target):
            if target == self.outputs[-1]:
                self.assertEqual((self.release / "bowl.json").read_bytes(), source.read_bytes())
                self.assertEqual(b"old", target.read_bytes())
                raise PermissionError("模拟最后一份报告被占用")
            return replace(source, target)

        with patch.object(Path, "replace", fail), self.assertRaisesRegex(PermissionError, "最后一份报告被占用"):
            official.prepare(self.release, self.build, self.lock)
        for path in self.outputs:
            self.assertEqual(b"old", path.read_bytes())
