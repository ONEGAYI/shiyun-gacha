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

    def test_budget_report_includes_the_full_food_directory(self):
        from base import inventory
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            archive = folder / "pack.zip"
            report = folder / "catalog.csv"
            with zipfile.ZipFile(archive, "w") as out:
                prefix = "assets/shiyun/food/new/"
                out.writestr(prefix + "food.json", '{"name":"新菜","categories":["主食"]}')
                out.writestr(prefix + "model.tray", struct.pack("<4sIII", b"TR01", 4, 6, 0))
                out.writestr(prefix + "textures/a.png", b"extra")
                out.writestr(prefix + "preview.webp", b"photo")
                out.writestr(prefix + "lettering.png", b"ink")
            inventory(archive, [{"id": "new", "model": "new"}], report)
            import csv
            with report.open(encoding="utf-8") as stream, zipfile.ZipFile(archive) as z:
                record = next(csv.DictReader(stream))
                self.assertEqual(sum(x.compress_size for x in z.infolist()), int(record["packed_bytes"]))

    def test_new_foods_keep_their_filling_and_search_terms(self):
        rows = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))["foods"]
        by_id = {row["id"]: row for row in rows}
        expected = {
            "coffee": ("咖啡", "饮品", "拿铁", {"rich", "brewed", "egg_milk"}),
            "fried_meat_pie": ("炸肉饼", "主食", "炸肉馅饼", {"fried", "wheat", "meat"}),
            "kao_leng_mian": ("烤冷面", "主食", "东北烤冷面", {"pan_fried", "egg_milk"}),
            "cheung_fun": ("肠粉", "主食", "鲜虾肠粉", {"steamed", "grains", "seafood"}),
        }
        self.assertEqual("粢饭团", by_id["rice_roll"]["name"])
        for key, (name, group, alias, tags) in expected.items():
            with self.subTest(key=key):
                self.assertIn(key, by_id)
                row = by_id[key]
                self.assertEqual((key, name), (row["model"], row["name"]))
                self.assertIn(group, row["categories"])
                self.assertTrue(tags <= set(row["tags"]))
                self.assertIn(alias, row["aliases"])
                self.assertTrue(row["description"].strip())

    def test_lunch_dishes_fit_plates_or_standalone_staples(self):
        rows = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))["foods"]
        menu = {r["name"]: r for r in rows}
        groups = {
            "主菜": ("青椒肉丝 农家小炒肉 鱼香肉丝 糖醋里脊 红烧排骨 宫保鸡丁 可乐鸡翅 土豆炖牛腩 酸菜鱼 油焖大虾 "
                   "辣子鸡 黄焖鸡 土豆烧鸡 白切鸡 黑椒牛柳 小炒黄牛肉 葱爆牛肉 水煮鱼 清蒸鲈鱼 红烧鱼 虾仁滑蛋"),
            "配菜": ("番茄炒蛋 麻婆豆腐 肉末茄子 酸辣土豆丝 青椒炒蛋 韭菜炒蛋 苦瓜炒蛋 家常豆腐 地三鲜 "
                   "干煸四季豆 手撕包菜 蒜蓉生菜 清炒西兰花 香菇油菜 干锅花菜 醋溜白菜"),
            "主食": "蛋炒饭 扬州炒饭 腊肠炒饭 干炒牛河 肉丝炒米粉 鸡蛋炒面 肉丝炒面 白米饭",
            "汤羹": "紫菜蛋花汤",
        }
        for group, names in groups.items():
            self.assertFalse(set(names.split()) - menu.keys(), group)
            for name in names.split():
                row = menu[name]
                self.assertIn(group, row["categories"], name)
                self.assertEqual(row["id"], row["model"])
                self.assertTrue(row["description"].strip(), name)
                self.assertTrue(row["aliases"], name)
        for name in "蛋炒饭 扬州炒饭 腊肠炒饭 干炒牛河 肉丝炒米粉 鸡蛋炒面 肉丝炒面".split():
            tags = menu[name]["tags"]
            self.assertIn("stir_fried", tags, name)
            self.assertIn("wheat" if name.endswith("炒面") else "grains", tags, name)
        self.assertTrue({"egg_milk", "meat", "produce"} <= set(menu["腊肠炒饭"]["tags"]))
        self.assertTrue({"seafood", "beans", "egg_milk"} <= set(menu["扬州炒饭"]["tags"]))
        self.assertIn("stewed", menu["土豆炖牛腩"]["tags"])
        self.assertIn("sweet_sour", menu["糖醋里脊"]["tags"])
        self.assertIn("hot_sour", menu["酸辣土豆丝"]["tags"])
        for name in ("虾仁滑蛋", "青椒炒蛋", "韭菜炒蛋", "苦瓜炒蛋"):
            self.assertIn("蛋品", menu[name]["categories"])
            self.assertTrue({"egg_milk", "stir_fried"} <= set(menu[name]["tags"]), name)
        for name, method in (("水煮鱼", "boiled"), ("清蒸鲈鱼", "steamed"), ("红烧鱼", "braised")):
            self.assertTrue({"seafood", method} <= set(menu[name]["tags"]), name)
        self.assertIn("beans", menu["家常豆腐"]["tags"])
        self.assertIn("produce", menu["清炒西兰花"]["tags"])

    def test_themes_own_their_food_without_splitting_staples(self):
        rows = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))["foods"]
        groups = {key: {r["id"] for r in rows if r.get("pack", "base") == key}
                  for key in ("base", "drinks-soups", "western")}
        self.assertEqual({"soy_milk", "coffee", "yogurt", "hulatang", "seaweed_egg_soup", "cola", "ice_cream"},
                         groups["drinks-soups"])
        self.assertEqual({"burger", "french_fries", "ramen", "fried_chicken"}, groups["western"])
        self.assertTrue({"congee", "wontons", "soy_cruller", "egg"} <= groups["base"])
        self.assertEqual(len(rows), sum(map(len, groups.values())))
        by_id = {r["id"]: r for r in rows}
        for key, name, group, tags in (
            ("burger", "汉堡", "主食", {"meat", "wheat"}),
            ("french_fries", "薯条", "配菜", {"fried", "produce"}),
            ("ramen", "拉面", "主食", {"boiled", "wheat"}),
            ("fried_chicken", "炸鸡", "主菜", {"fried", "meat"}),
            ("cola", "可乐", "饮品", {"cold", "sugar"}),
            ("ice_cream", "冰淇淋", "点心", {"cold", "egg_milk"}),
        ):
            row = by_id[key]
            self.assertEqual((name, key), (row["name"], row["model"]))
            self.assertIn(group, row["categories"])
            self.assertTrue(tags <= set(row["tags"]), name)
            self.assertTrue(row["aliases"] and row["description"].strip(), name)

    def test_official_rows_have_no_missing_labels_or_duplicate_ids(self):
        source = json.loads((ART / "catalog.json").read_text(encoding="utf-8"))
        rows = source["foods"]
        original = set("shaomai har_gow soy_milk egg lava_bun buns huajuan custard braise wontons congee "
                       "soy_cruller yogurt scallion_pie jianbing roujiamo hot_noodles hulatang rice_roll "
                       "sandwich corn_yam".split())
        self.assertTrue(original <= {row["id"] for row in rows})
        self.assertEqual(len(rows), len({row["model"] for row in rows}))
        self.assertEqual(len(rows), len({row["id"] for row in rows}))
        facets = source["facets"]
        self.assertEqual("冲调", facets["method"]["tags"].get("brewed"))
        self.assertEqual("炒制", facets["method"]["tags"].get("stir_fried"))
        self.assertEqual("炖煮", facets["method"]["tags"].get("stewed"))
        self.assertEqual("酸甜", facets["flavor"]["tags"].get("sweet_sour"))
        self.assertEqual("酸辣", facets["flavor"]["tags"].get("hot_sour"))
        self.assertEqual("冷制", facets["method"]["tags"].get("cold"))
        self.assertEqual("糖", facets["ingredient"]["tags"].get("sugar"))
        self.assertEqual(26, sum(len(f["tags"]) for f in facets.values()))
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
        from contextlib import ExitStack
        base = Path(os.environ["SHIYUN_BASE_PACK"])
        with ExitStack() as stack:
            packs = {}
            for name in ("base", "drinks-soups", "western"):
                key = "SHIYUN_" + name.upper().replace("-", "_") + "_PACK"
                path = Path(os.environ.get(key, base.with_name(name + ".sypack")))
                pack = packs[name] = stack.enter_context(zipfile.ZipFile(path))
                self.assertEqual("@shiyun/" + name, json.loads(pack.read("manifest.json"))["id"])
                expected = ["assets/shiyun/food/" + item["id"] + "/" for item in source["foods"]
                            if item.get("pack", "base") == name]
                folders = [p.removesuffix("food.json") for p in pack.namelist() if p.endswith("/food.json")]
                self.assertEqual(expected, folders, name)
                self.assertEqual(set(expected), {"/".join(p.split("/")[:4]) + "/" for p in pack.namelist()
                                                 if p.startswith("assets/shiyun/food/")})
            for row in source["foods"]:
                pack = packs[row.get("pack", "base")]
                folder = "assets/shiyun/food/" + row["id"] + "/"
                key = row["model"]
                food = json.loads(pack.read(folder + "food.json"))
                self.assertEqual(["shiyun:tag/" + key for key in row["tags"]], food["tags"])
                for tag in food["tags"]:
                    entry = json.loads(pack.read("assets/" + tag.replace(":", "/") + ".json"))
                    self.assertIn("assets/" + entry["facet"].replace(":", "/") + ".json", pack.namelist())
                for field in ("name", "categories", "aliases", "description"):
                    self.assertEqual(row.get(field), food.get(field), (key, field))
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
                atlas = Image.open(BytesIO(original[16+old.nbytes+faces.nbytes:]))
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
                        if atlas.crop((0, top, width, top+height)).getcolors(256) is not None:
                            self.assertEqual(image.mode, "P", "拆槽不应把索引图展开成 24 位")
                        self.assertEqual(atlas.crop((0, top, width, top + height)).convert("RGB").tobytes(),
                                         image.convert("RGB").tobytes())
                    self.assertEqual(slot.name + "-v1", slot.layout)
                self.assertEqual(21888, first)
