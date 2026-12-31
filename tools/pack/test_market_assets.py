"""随附精选的交接契约；夹具不依赖官方发布目录、旧整包或生产密钥。"""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from PIL import Image

import market_assets


INDEX = "shiyun-index.json"
FEATURED = range(1, 80, 5)  # 保留原来的 16 道，新增餐品只随附预览。
NAMES = {INDEX, *(f"thumb-plate_{i}.webp" for i in range(100)),
         *(f"dish-plate_{i}-1.2.3.sypack" for i in FEATURED)}


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def make_market(folder, count=100):
    folder.mkdir()
    image = BytesIO()
    Image.new("RGB", (16, 16), "red").save(image, "WEBP")
    thumb = image.getvalue()
    foods = []
    for i in range(count):
        slug = f"plate_{i}"
        package = f"@shiyun/food-{slug}"
        name = f"点心 {i}"
        data = BytesIO()
        with ZipFile(data, "w") as archive:
            archive.writestr(ZipInfo("manifest.json"), json.dumps(
                {"format": 1, "id": package, "name": name, "authors": ["作者"], "version": "1.2.3"}))
            root = f"assets/shiyun/food/{slug}/"
            archive.writestr(ZipInfo(root + "food.json"), json.dumps({"name": name, "categories": ["点心"]}))
            archive.writestr(ZipInfo(root + "preview.webp"), thumb)
        pack = data.getvalue()
        dish, preview = f"dish-{slug}-1.2.3.sypack", f"thumb-{slug}.webp"
        (folder / dish).write_bytes(pack)
        (folder / preview).write_bytes(thumb)
        base = "https://example.org/v1/" if i % 2 else ""
        foods.append({"id": f"shiyun:food/{slug}", "packId": package, "version": "1.2.3",
                      "name": name, "description": "", "theme": "早餐", "categories": ["点心"],
                      "tags": [], "aliases": [], "featured": i in FEATURED, "bytes": len(pack),
                      "sha256": sha256(pack).hexdigest(), "url": base + dish, "preview": base + preview,
                      "previewSha256": sha256(thumb).hexdigest(), "minFormat": 1})
    catalog = {"namespace": "shiyun", "name": "测试目录", "author": "作者", "revision": 1,
               "description": "", "license": "测试", "homepage": "https://example.org", "foods": foods}
    write(folder / INDEX, {"format": 2, **catalog})
    (folder / "shiyun-offline.zip").write_bytes(b"not for APK")
    return catalog


class MarketAssetsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.lock = self.root / "art/market.lock.json"
        self.lock.parent.mkdir()

    def test_read_lock_only_accepts_the_exact_safe_delivery_list(self):
        files = dict.fromkeys(NAMES, "a" * 64)
        lock = {"format": 1, "files": files}
        write(self.lock, lock)
        self.assertEqual(lock, market_assets.read_lock(self.lock))
        for bad in (dict(lock, format=True), dict(lock, fingerprint="bad"),
                    dict(lock, files={INDEX: "a" * 64}),
                    dict(lock, files={**files, **{f"thumb-plate_{i}.webp": "a" * 64 for i in range(1025)}}),
                    dict(lock, files={**files, "base.sypack": "c" * 64}),
                    dict(lock, files={**files, "legacy.json": "c" * 64}),
                    dict(lock, files={**files, "dish-plate_1-1.2.4.sypack": "c" * 64}),
                    dict(lock, files={**files, INDEX: "not a digest"})):
            write(self.lock, bad)
            with self.assertRaises(ValueError):
                market_assets.read_lock(self.lock)
        for other in (None, "../thumb-plate_1.webp", "thumb-a\\b.webp", "thumb-plate_100.webp",
                      "dish-plate_1-latest.sypack"):
            changed = files.copy()
            changed.pop("thumb-plate_1.webp")
            if other:
                changed[other] = "a" * 64
            write(self.lock, dict(lock, files=changed))
            with self.subTest(name=other), self.assertRaises(ValueError):
                market_assets.read_lock(self.lock)
        self.lock.write_text('{"format":1,' + json.dumps(lock)[1:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "重复"):
            market_assets.read_lock(self.lock)

    def test_pin_locks_the_plain_index_and_only_the_featured_slice(self):
        folder = self.root / "本地 发布"
        make_market(folder)
        market_assets.pin(folder, self.lock)
        self.assertEqual({"format": 1,
                          "files": {name: sha256((folder / name).read_bytes()).hexdigest() for name in NAMES}},
                         market_assets.read_lock(self.lock))

    def test_catalog_controls_both_the_number_of_previews_and_the_selection(self):
        release = self.root / "market"
        make_market(release, count=3)
        market_assets.pin(release, self.lock)
        assets = self.root / "assets"
        market_assets.prepare(release, assets, self.lock)
        self.assertEqual({INDEX, "thumb-plate_0.webp", "thumb-plate_1.webp", "thumb-plate_2.webp",
                          "dish-plate_1-1.2.3.sypack"}, {p.name for p in (assets / "market").iterdir()})

    def test_pin_rejects_invalid_selection_before_touching_the_lock(self):
        release = self.root / "market"
        catalog = make_market(release)
        self.lock.write_bytes(b"previous")
        first = catalog["foods"][1]
        for change in ({"minFormat": 2}, {"featured": 1}, {"packId": "@shiyun/base"},
                       {"preview": "../thumb-plate_1.webp"}, {"bytes": first["bytes"] + 1}):
            foods = catalog["foods"].copy()
            foods[1] = dict(first, **change)
            write(release / INDEX, {"format": 2, **catalog, "foods": foods})
            with self.subTest(change=change), self.assertRaises(ValueError):
                market_assets.pin(release, self.lock)
            self.assertEqual(b"previous", self.lock.read_bytes())

    def test_old_migration_table_is_ignored_in_release_and_removed_from_build(self):
        release = self.root / "market"
        make_market(release)
        obsolete = release / "legacy.json"
        obsolete.write_bytes(b"not part of this release")
        market_assets.pin(release, self.lock)
        self.assertEqual(NAMES, market_assets.read_lock(self.lock)["files"].keys())
        assets = self.root / "assets"
        target = assets / "market"
        target.mkdir(parents=True)
        (target / "legacy.json").write_bytes(b"previous")
        market_assets.prepare(release, assets, self.lock)
        self.assertEqual(NAMES, {p.name for p in target.iterdir()})
        self.assertEqual(b"not part of this release", obsolete.read_bytes())

    def test_pin_checks_the_actual_dish_and_preview_even_when_the_index_matches_their_digests(self):
        folder = self.root / "market"
        catalog = make_market(folder)
        row = catalog["foods"][1]
        other = (folder / "dish-plate_0-1.2.3.sypack").read_bytes()
        for name, data, metadata in (
                ("dish-plate_1-1.2.3.sypack", other, {"sha256": sha256(other).hexdigest(), "bytes": len(other)}),
                ("thumb-plate_1.webp", b"bad", {"previewSha256": sha256(b"bad").hexdigest()})):
            target = folder / name
            saved = target.read_bytes()
            target.write_bytes(data)
            catalog["foods"][1] = dict(row, **metadata)
            write(folder / INDEX, {"format": 2, **catalog})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                market_assets.pin(folder, self.lock)
            target.write_bytes(saved)
        self.assertFalse(self.lock.exists())

    def test_prepare_refuses_a_different_format_or_lock_before_reading_dishes(self):
        release = self.root / "market"
        make_market(release)
        market_assets.pin(release, self.lock)
        lock = market_assets.read_lock(self.lock)
        (release / "dish-plate_1-1.2.3.sypack").unlink()
        for changed, reason in ((dict(lock, format=2), "格式"),
                                (dict(lock, files={**lock["files"], INDEX: "e" * 64}), INDEX)):
            write(self.lock, changed)
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                market_assets.prepare(release, self.root / "assets", self.lock)
            self.assertFalse((self.root / "assets").exists())

    def test_prepare_requires_the_exact_previews_and_featured_dishes_of_the_pinned_catalog(self):
        release = self.root / "market"
        make_market(release)
        market_assets.pin(release, self.lock)
        lock = market_assets.read_lock(self.lock)
        for name in ("thumb-plate_100.webp", "dish-plate_0-1.2.3.sypack",
                     "thumb-plate_99.webp", "dish-plate_1-1.2.3.sypack"):
            files = lock["files"].copy()
            if name in files:
                del files[name]
            else:
                files[name] = "a" * 64
            write(self.lock, dict(lock, files=files))
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                market_assets.prepare(release, self.root / "assets", self.lock)
            self.assertFalse((self.root / "assets").exists())

    def test_bad_format_and_each_unpinned_input_leave_the_last_delivery_untouched(self):
        folder = self.root / "market"
        make_market(folder)
        market_assets.pin(folder, self.lock)
        pinned = self.lock.read_bytes()
        assets = self.root / "assets"
        target = assets / "market"
        target.mkdir(parents=True)
        old = target / "dish-plate_1-1.2.2.sypack"
        old.write_bytes(b"previous")
        for name in (INDEX, "thumb-plate_99.webp", "dish-plate_76-1.2.3.sypack"):
            path = folder / name
            saved = path.read_bytes()
            path.write_bytes(saved + b" ")
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, name):
                market_assets.prepare(folder, assets, self.lock)
            path.write_bytes(saved)
        wire = json.loads((folder / INDEX).read_bytes())
        wire["format"] = 1
        write(folder / INDEX, wire)
        with self.assertRaisesRegex(ValueError, "格式"):
            market_assets.pin(folder, self.lock)
        self.assertEqual(pinned, self.lock.read_bytes())
        self.assertEqual([old], list(target.iterdir()))
        self.assertEqual(b"previous", old.read_bytes())

    def test_prepare_cannot_overwrite_input_and_restores_files_after_a_late_error(self):
        folder = self.root / "market"
        make_market(folder)
        market_assets.pin(folder, self.lock)
        with self.assertRaisesRegex(ValueError, "发布输入"):
            market_assets.prepare(folder, self.root, self.lock)
        assets = self.root / "assets"
        target = assets / "market"
        target.mkdir(parents=True)
        (target / INDEX).write_bytes(b"previous")
        original = Path.replace

        def replace(src, dest):
            if dest == target / "dish-plate_76-1.2.3.sypack":
                raise PermissionError("文件被占用")
            return original(src, dest)

        with patch.object(Path, "replace", replace), self.assertRaises(PermissionError):
            market_assets.prepare(folder, assets, self.lock)
        self.assertEqual({INDEX: b"previous"}, {p.name: p.read_bytes() for p in target.iterdir()})

    def test_cli_builds_offline_from_the_locked_slice_and_drops_old_versions(self):
        # 把命令行入口放进独立小工程，不能触及本仓真实锁。
        tools = self.root / "tools/pack"
        tools.mkdir(parents=True)
        for module in ("market_assets", "market_publish", "sypack", "tray_model", "handoff"):
            shutil.copyfile(Path(__file__).with_name(module + ".py"), tools / (module + ".py"))

        def cli(*args):
            return subprocess.run([sys.executable, "-B", tools / "market_assets.py", *args],
                                  cwd=self.root / "art", capture_output=True, encoding="utf-8",
                                  env=dict(os.environ, PYTHONUTF8="1"))

        release = self.root / "本地 发布"
        make_market(release)
        result = cli("pin", release)
        self.assertEqual(0, result.returncode, result.stderr)
        pinned = self.lock.read_bytes()
        for path in release.iterdir():
            if path.name not in NAMES:
                path.unlink()
        assets = self.root / "打包 目标/assets"
        target = assets / "market"
        target.mkdir(parents=True)
        (target / "dish-plate_1-1.2.2.sypack").write_bytes(b"obsolete")
        (assets / "stage.bin").write_bytes(b"keep")
        result = cli("prepare", release, assets)
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(NAMES, {path.name for path in target.iterdir()})
        for path in target.iterdir():
            self.assertEqual((release / path.name).read_bytes(), path.read_bytes())
        self.assertEqual(b"keep", (assets / "stage.bin").read_bytes())
        self.assertEqual(pinned, self.lock.read_bytes())
        (release / "thumb-plate_0.webp").unlink()
        result = cli("prepare", release, assets)
        self.assertNotEqual(0, result.returncode)
        self.assertIn("thumb-plate_0.webp", result.stderr)
        self.assertIn("SHIYUN_OFFICIAL", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
