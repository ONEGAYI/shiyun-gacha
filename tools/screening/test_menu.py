"""正式片名和官方菜单来自稳定路径和随附包快照，不改变用户文件。"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import history
import room_server
from menu_catalog import menu_assets
from package_room import MODULES, publish


class MenuTests(unittest.TestCase):
    def test_program_and_launchers_are_replaced_from_their_final_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "样片 交付"
            sources = {}
            replace = Path.replace

            def install(source, target):
                if target.parent == dest:
                    sources[target.name] = source.parent
                return replace(source, target)

            with patch.object(Path, "replace", install):
                publish(dest)
            self.assertEqual({"Shiyun-Screening.pyz": dest, "打开样片室.cmd": dest, "关闭样片室.cmd": dest},
                             sources)

    def test_final_cuts_have_independent_editions(self):
        for path, meal, title in (
            ("v22_3-animatic/V22.3-一匙载舟·过桥听水（实录拟音版）.mp4", "午餐", "一匙载舟"),
            ("v26_7-animatic/V26.7-早雀打滑·晨窗听雀（实录拟音版）.mp4", "早餐", "早雀打滑"),
            ("v30_4-animatic/V30.4-折夜成席·月归灯下（弦乐连奏版）.mp4", "晚餐", "折夜成席"),
        ):
            row = history.describe(path, 10)
            self.assertEqual(("1.0", meal, title, True),
                             (row["version"], row.get("series"), row["title"], row["primary"]))
        self.assertEqual("V22.3", history.describe("v22_3-animatic/test.mp4", 3)["version"])

    def test_managed_copies_keep_the_meal_after_reopening(self):
        from vault import Vault
        with tempfile.TemporaryDirectory() as tmp, patch("vault._probe", return_value={"duration": 10}):
            root = Path(tmp)
            for key in history._FINAL:
                folder, name = key.split("-", 1)
                path = root / folder.replace("_", ".") / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")
            args = (root, root/"research", root/"temp", root/"screening-room")
            room = Vault(*args)
            for film in room.items():
                room.change(film["id"], "copy", {})
            copies = [film for film in Vault(*args).items() if film["managed"]]
            self.assertCountEqual([("早餐", "1.0"), ("午餐", "1.0"), ("晚餐", "1.0")],
                                  [(f.get("series"), f["version"]) for f in copies])

    def test_stale_local_art_cannot_break_the_shelf_or_be_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "stale.sypack"
            with zipfile.ZipFile(pack, "w") as z:
                z.writestr("assets/shiyun/food/egg/preview.webp", b"preview")
            for issue in (KeyError, zipfile.BadZipFile):
                with self.subTest(issue=issue.__name__):
                    if issue is zipfile.BadZipFile:
                        pack.write_bytes(b"PK")
                    with self.assertLogs(level="WARNING"):
                        self.assertEqual(menu_assets(), menu_assets(pack))
                    dest = Path(tmp) / "release"
                    with self.assertRaises(issue):
                        publish(dest, pack)
                    self.assertFalse((dest / "Shiyun-Screening.pyz").exists())

    def test_phone_catalog_and_stills_only(self):
        data = json.loads(menu_assets(None)["menu.json"])
        self.assertEqual(["类别", "口味", "做法", "食材"], [a["name"] for a in data["axes"]])
        lock = Path(__file__).resolve().parents[2] / "art/official.lock.json"
        foods = json.loads(lock.read_text(encoding="utf-8"))["catalog"]["foods"]
        self.assertEqual(["shiyun:food/" + f["id"] for f in foods], [x["id"] for x in data["items"]])
        self.assertEqual([f["name"] for f in foods], [x["name"] for x in data["items"]])
        egg = next(x for x in data["items"] if x["id"] == "shiyun:food/egg")
        self.assertEqual("茶叶蛋", egg["name"])
        self.assertEqual(["水煮"], egg["labels"]["method"])
        with tempfile.TemporaryDirectory() as tmp:
            pack = Path(tmp) / "base.sypack"
            with zipfile.ZipFile(pack, "w") as z:
                for item in data["items"]:
                    folder = "assets/" + item["id"].replace(":", "/") + "/"
                    z.writestr(folder + "preview.webp", b"preview")
                    z.writestr(folder + "model.tray", b"model")
            with zipfile.ZipFile(publish(Path(tmp)/"out", pack)) as z:
                info = json.loads(z.read("static/menu.json"))
                self.assertEqual(len(info["items"]), len(foods))
                for item in info["items"]:
                    self.assertEqual(z.read("static/" + item["image"]), b"preview")
                self.assertFalse(any(n.endswith((".tray", ".sypack")) for n in z.namelist()))


class ThemeMenuTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.packs = root / "app/build/packs"
        self.packs.mkdir(parents=True)
        self.dest = root / "out"
        self.base = self.packs / "base.sypack"
        self.western = self.packs / "western.sypack"
        self.drinks = self.packs / "drinks-soups.sypack"
        self.catalog = {
            "facets": {"method": {"name": "做法", "tags": {"boiled": "水煮"}}},
            "foods": [
                dict(id="coffee", name="咖啡", categories=["饮品"], tags=[], pack="drinks-soups"),
                dict(id="egg", name="茶叶蛋", categories=["蛋品"], tags=["boiled"]),
                dict(id="ramen", name="拉面", categories=["主食"], tags=["boiled"], pack="western"),
                dict(id="cola", name="可乐", categories=["饮品"], tags=[], pack="drinks-soups"),
            ],
        }
        self.lock = root / "official.lock.json"
        self.lock.write_text(json.dumps({"format": 1, "catalog": self.catalog}), encoding="utf-8")
        self.enterContext(patch("menu_catalog.OFFICIAL_LOCK", self.lock))
        self.enterContext(patch.object(room_server, "__file__", str(root / "tools/screening/room_server.py")))

    def write_pack(self, path, *keys):
        with zipfile.ZipFile(path, "w") as z:
            for key in keys:
                z.writestr(f"assets/shiyun/food/{key}/preview.webp", f"{path.stem}:{key}".encode())
                z.writestr(f"assets/shiyun/food/{key}/model.tray", b"model")
            z.writestr("assets/shiyun/food/extra/preview.webp", b"other")
            z.writestr("refs/photo.jpg", b"photo")
            z.writestr("cache/index.json", b"cache")

    def write_lock(self, *packs):
        lock = {"format": 1, "catalog": {**self.catalog, "packs": list(packs)},
                "packs": {key: {} for key in reversed(packs)}}
        self.lock.write_text(json.dumps(lock), encoding="utf-8")

    def test_new_lock_can_add_and_drop_packs_without_base(self):
        self.catalog["foods"][1]["pack"] = "night-bites"
        self.write_lock("western", "night-bites", "drinks-soups")
        self.write_pack(self.packs / "night-bites.sypack", "egg")
        self.write_pack(self.western, "ramen")
        self.write_pack(self.drinks, "coffee", "cola")
        self.assertEqual(b"night-bites:egg", room_server.assets()["food/egg.webp"])
        for entry in (self.packs, self.western):
            with self.subTest(entry=entry), zipfile.ZipFile(publish(self.dest, entry)) as z:
                self.assertEqual(b"western:ramen", z.read("static/food/ramen.webp"))
                self.assertEqual(b"night-bites:egg", z.read("static/food/egg.webp"))

        self.catalog["foods"][2]["pack"] = "night-bites"
        self.write_lock("drinks-soups", "night-bites")
        self.write_pack(self.packs / "night-bites.sypack", "egg", "ramen")
        self.western.write_bytes(b"stale")
        with zipfile.ZipFile(publish(self.dest, self.packs)) as z:
            self.assertEqual(b"night-bites:ramen", z.read("static/food/ramen.webp"))

    def test_full_base_only_stands_alone_when_explicitly_selected(self):
        self.catalog["foods"][1]["pack"] = "base"
        self.write_lock("base", "western", "drinks-soups")
        self.write_pack(self.base, "egg", "coffee", "cola", "ramen")
        previous = publish(self.dest, self.base)
        saved = previous.read_bytes()
        with zipfile.ZipFile(previous) as z:
            self.assertEqual(b"base:ramen", z.read("static/food/ramen.webp"))

        with self.assertLogs(level="WARNING") as warning:
            self.assertEqual(menu_assets(), room_server.assets())
        self.assertIn("western.sypack", warning.output[0])
        with self.assertRaisesRegex(FileNotFoundError, r"western\.sypack"):
            publish(self.dest, self.packs)
        self.write_pack(self.western)
        with self.assertRaisesRegex(KeyError, r"western\.sypack"):
            publish(self.dest, self.packs)
        self.assertEqual(saved, previous.read_bytes())

        self.write_pack(self.western, "ramen")
        self.write_pack(self.drinks, "coffee", "cola")
        with zipfile.ZipFile(publish(self.dest, self.packs)) as z:
            self.assertEqual(b"western:ramen", z.read("static/food/ramen.webp"))

    def test_invalid_lock_keys_are_rejected_before_reading_any_pack(self):
        self.catalog["foods"][1]["pack"] = "base"
        for keys in ((), ("base", "base"), ("base", "../outside"), ("base", "nul")):
            with self.subTest(keys=keys):
                self.write_lock(*keys)
                with self.assertRaisesRegex(ValueError, r"catalog\.packs"):
                    menu_assets(self.packs, strict=True)
        self.write_lock("base", "western", "drinks-soups")
        lock = json.loads(self.lock.read_text(encoding="utf-8"))
        del lock["packs"]["western"]
        self.lock.write_text(json.dumps(lock), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, r"catalog\.packs"):
            menu_assets()

    def test_duplicate_lock_fields_cannot_be_overwritten_by_valid_values(self):
        self.catalog["foods"][1]["pack"] = "base"
        self.write_lock("base", "western", "drinks-soups")
        self.write_pack(self.base, "egg")
        self.write_pack(self.western, "ramen")
        self.write_pack(self.drinks, "coffee", "cola")
        previous = publish(self.dest)
        saved = previous.read_bytes()
        valid = self.lock.read_text(encoding="utf-8")
        for field, shadow in (('"packs":', '["missing"]'), ('"pack":', '"missing"'), ('"western":', '{}')):
            with self.subTest(field=field):
                duplicate = valid.replace(field, f"{field} {shadow}, {field}", 1)
                self.lock.write_text(duplicate, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "重复"):
                    publish(self.dest, self.packs)
                self.assertEqual(saved, previous.read_bytes())
                with self.assertRaisesRegex(ValueError, "重复"):
                    menu_assets()

    def test_undeclared_file_cannot_replace_a_missing_locked_pack(self):
        self.catalog["foods"][1]["pack"] = "base"
        self.write_lock("base", "western", "drinks-soups")
        self.write_pack(self.drinks, "coffee", "cola")
        self.write_pack(self.western, "ramen")
        for name in ("stale.sypack", "base.zip"):
            with self.subTest(name=name):
                stale = self.packs / name
                self.write_pack(stale, "egg")
                with self.assertRaises(KeyError) as error:
                    publish(self.dest, stale)
                self.assertIn(name, str(error.exception))

    def test_new_lock_requires_an_explicit_known_owner_and_no_empty_pack(self):
        egg = self.catalog["foods"][1]
        for fields in ({}, {"pack": "unlisted"}, {"pack": ["base"]}):
            with self.subTest(fields=fields):
                self.catalog["foods"][1] = {**egg, **fields}
                self.write_lock("base", "western", "drinks-soups")
                with self.assertRaisesRegex(ValueError, "egg"):
                    menu_assets(self.packs, strict=True)
        self.catalog["foods"][1] = {**egg, "pack": "base"}
        self.write_lock("base", "western", "drinks-soups", "desserts")
        with self.assertRaisesRegex(ValueError, "desserts"):
            menu_assets()
        self.catalog["foods"].append({**egg, "pack": "desserts"})
        self.write_lock("base", "western", "drinks-soups", "desserts")
        with self.assertRaisesRegex(ValueError, "egg"):
            menu_assets()

    def test_source_and_offline_bundle_use_the_declared_packs_in_catalog_order(self):
        self.write_pack(self.base, "egg", "coffee")  # 旧小图不能顶替主题包
        self.write_pack(self.western, "ramen")
        self.write_pack(self.drinks, "cola", "coffee")
        (self.packs / "unrelated.sypack").write_bytes(b"not a zip")
        source = room_server.assets()
        data = json.loads(source["menu.json"])
        self.assertEqual(["咖啡", "茶叶蛋", "拉面", "可乐"], [i["name"] for i in data["items"]])
        self.assertEqual(["饮品", "蛋品", "主食"], data["axes"][0]["choices"])
        self.assertEqual(["水煮"], data["items"][2]["labels"]["method"])
        photos = {
            "food/coffee.webp": b"drinks-soups:coffee",
            "food/egg.webp": b"base:egg",
            "food/ramen.webp": b"western:ramen",
            "food/cola.webp": b"drinks-soups:cola",
        }
        self.assertEqual(list(photos), [i.get("image") for i in data["items"]])
        self.assertEqual(photos, {k: source[k] for k in photos})
        expected = {"__main__.py", *MODULES} | {"static/" + p for p in (*room_server.STATIC, *photos, "menu.json")}
        for entry in (self.base, self.packs):
            with self.subTest(entry=entry):
                archive = publish(self.dest, entry)
                with zipfile.ZipFile(archive) as z:
                    self.assertCountEqual(expected, z.namelist())
                with patch.object(sys, "argv", [str(archive)]):
                    offline = room_server.assets()
                self.assertEqual(source, {k: v for k, v in offline.items() if k not in room_server.STATIC})

    def test_complete_single_file_still_works_with_a_themed_catalog(self):
        self.write_pack(self.base, "egg", "coffee", "cola", "ramen")
        with zipfile.ZipFile(publish(self.dest, self.base)) as z:
            self.assertEqual(b"base:cola", z.read("static/food/cola.webp"))
            self.assertEqual(b"base:ramen", z.read("static/food/ramen.webp"))

    def test_unknown_lock_format_cannot_replace_the_offline_bundle(self):
        previous = publish(self.dest)
        saved = previous.read_bytes()
        lock = json.loads(self.lock.read_text(encoding="utf-8"))
        for version in (2, True, 1.0):
            with self.subTest(version=version):
                lock["format"] = version
                self.lock.write_text(json.dumps(lock), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, r"official\.lock\.json"):
                    publish(self.dest)
                self.assertEqual(saved, previous.read_bytes())

    def test_missing_or_stale_theme_keeps_all_text_and_does_not_replace_the_last_bundle(self):
        text = room_server.assets()
        self.assertEqual({"menu.json"}, set(text))
        items = json.loads(text["menu.json"])["items"]
        self.assertEqual(4, len(items))
        self.assertFalse(any("image" in i for i in items))
        previous = publish(self.dest)
        saved = previous.read_bytes()
        self.write_pack(self.base, "egg")
        self.write_pack(self.drinks, "coffee", "cola")
        for issue, error in (("缺包", FileNotFoundError), ("缺图", KeyError),
                             ("空图", zipfile.BadZipFile), ("坏包", zipfile.BadZipFile)):
            with self.subTest(issue=issue):
                if issue == "缺图":
                    self.write_pack(self.western)
                elif issue == "空图":
                    with zipfile.ZipFile(self.western, "w") as z:
                        z.writestr("assets/shiyun/food/ramen/preview.webp", b"")
                elif issue == "坏包":
                    self.western.write_bytes(b"broken")
                with self.assertLogs(level="WARNING") as log:
                    self.assertEqual(text, room_server.assets())
                self.assertIn(self.western.name, log.output[0])
                with self.assertRaisesRegex(error, r"western\.sypack"):
                    publish(self.dest, self.base)
                self.assertEqual(saved, previous.read_bytes())
