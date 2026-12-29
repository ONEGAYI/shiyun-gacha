"""正式片名和官方菜单来自稳定路径和手机菜谱，不改变用户文件。"""
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import history
from package_room import publish


class MenuTests(unittest.TestCase):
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
        from unittest.mock import patch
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
        from menu_catalog import menu_assets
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
        from menu_catalog import menu_assets
        data = json.loads(menu_assets(None)["menu.json"])
        self.assertEqual(["类别", "口味", "做法", "食材"], [a["name"] for a in data["axes"]])
        from menu_catalog import CATALOG
        foods = json.loads(CATALOG.read_text(encoding="utf-8"))["foods"]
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
