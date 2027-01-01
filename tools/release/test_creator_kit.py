"""在仓库外解开开发者工具包，按制作者实际使用的路径造包。"""
import csv
from importlib.util import find_spec
from io import BytesIO
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

if __package__:
    from . import creator_kit
else:
    import creator_kit


ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "tools/release/creator_kit.py"
# 不执行 sitecustomize 或 .pth，防止开发机的可编辑安装悄悄补上 ZIP 缺失的模块。
PYTHON = [sys.executable, "-B", "-S", "-X", "utf8"]
CLI = "tools/pack/cli.py"


class CreatorKitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.output = self.work / "交付 目录/shiyun-pack-kit-v1.0.0.zip"
        self.kit = self.work / "解开 工具包"
        # 不继承工作树、其他套件等 PYTHONPATH；只透传外部依赖的安装目录。
        libraries = dict.fromkeys(str(Path(spec.origin).resolve().parents[1])
                                  for name in ("numpy", "PIL", "numba", "llvmlite")
                                  if (spec := find_spec(name)))
        self.env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONPATH=os.pathsep.join(libraries))
        self.run_ok([*PYTHON, "-E", BUILDER, "--output", self.output], self.work)
        with zipfile.ZipFile(self.output) as archive:
            archive.extractall(self.kit)

    def run_ok(self, command, cwd, *, env=None):
        result = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", env=env or self.env)
        self.assertEqual(0, result.returncode, f"{command}\n{result.stdout}\n{result.stderr}")
        return result.stdout + result.stderr

    def test_kit_is_replaced_from_the_delivery_directory(self):
        original = self.output.read_bytes()
        self.output.write_bytes(b"previous")
        replace = Path.replace
        installed = []

        def install(source, target):
            if target == self.output:
                self.assertEqual(b"previous", target.read_bytes())
                installed.append(source.parent)
            return replace(source, target)

        with patch.object(Path, "replace", install):
            creator_kit.publish(self.output)
        self.assertEqual([self.output.parent], installed)
        self.assertEqual(original, self.output.read_bytes())
        self.assertEqual([self.output], list(self.output.parent.iterdir()))

    def test_repeatable_and_only_creator_files(self):
        second = self.work / "另一版附件/shiyun-pack-kit-v3.8.1.zip"
        self.run_ok([*PYTHON, BUILDER, "--output", second], self.work)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(second) as archive:
            self.assertEqual({(1980, 1, 1, 0, 0, 0)}, {item.date_time for item in archive.infolist()})
            self.assertCountEqual(archive.namelist(), [
                "README.md", "SDK_VERSION", "shiyun-pack.cmd",
                "tools/art/requirements.txt", "tools/art/requirements-sdk.txt",
                *("tools/breakfast/" + name for name in (
                    "kitchen.py", "tray_core.py", "mobile_trays.py", "compact.py",
                    "tray_quality.py", "catalog_stills.py",
                )),
                *("tools/pack/" + name for name in (
                    "cli.py", "sypack.py", "glb.py", "tray_model.py", "templates.py", "egg_patterns.py",
                    "template_shapes.py", "shape_glb.py", "lettering.py", "collection.py", "food_cost.py",
                    "pack_list.py", "handoff.py", "market_publish.py", "MARKET.md",
                    "MODEL.md", "TEXTURES.md", "LABELS.md", "SDK.md",
                    "example/LICENSE", "example/manifest.json", "example/assets/teahouse/food/egg/food.json",
                    "steamer/manifest.json", "steamer/assets/river/food/cheung_fun/food.json",
                    "cuisine/manifest.json", "cuisine/assets/china/facet/cuisine.json",
                    "cuisine/assets/china/tag/cantonese.json", "cuisine/assets/china/tag/hubei.json",
                    "cuisine/assets/china/bindings/places.json",
                ))
            ])
            for path in archive.namelist():
                if path.endswith((".py", ".cmd", ".json", "/LICENSE")):
                    self.assertEqual((ROOT / path).read_bytes(), archive.read(path), path)
            self.assertEqual(b"1.2.0\n", archive.read("SDK_VERSION"))
            pins = archive.read("tools/art/requirements.txt").decode().splitlines()
            self.assertEqual(["numpy", "pillow"], sorted(line.split("==")[0].lower() for line in pins))
            advanced = archive.read("tools/art/requirements-sdk.txt").decode().splitlines()
            self.assertEqual(["-r requirements.txt", "numba"], [line.split("==")[0].lower() for line in advanced])
            self.assertNotIn("tools/art/requirements-market.txt", archive.namelist())
            locked = (ROOT / "tools/art/requirements.txt").read_text().splitlines()
            self.assertTrue(set(pins + advanced[1:]) <= set(locked))

    def test_unpacked_pack_list_and_lock_need_only_the_standard_library(self):
        script = """
from pack_list import pack_keys, locked_pack_keys
catalog = {"packs": ["tea", "cake"]}
lock = {"format": 1, "catalog": catalog, "packs": {"cake": {}, "tea": {}}}
print(*pack_keys(catalog))
print(*locked_pack_keys(lock))
"""
        output = self.run_ok([*PYTHON, "-E", "-c", script], self.kit / "tools/pack")
        self.assertEqual(["tea cake", "tea cake"], output.splitlines())

    @unittest.skipUnless(find_spec("PIL"), "市场发布需要 Pillow")
    def test_unpacked_market_cli_publishes_a_complete_offline_example(self):
        from PIL import Image

        example = self.kit / "tools/pack/example"
        Image.new("RGB", (12, 8), "orange").save(example / "assets/teahouse/food/egg/preview.webp")
        self.run_ok([*PYTHON, CLI, "build", example, "-o", "egg.sypack"], self.kit)
        meta = {"namespace": "teahouse", "name": "小茶馆", "author": "茶馆", "license": "示例",
                "description": "点心单", "homepage": "", "revision": 1, "themes": {"点心": ["egg"]},
                "featured": ["egg"], "versions": {"egg": "1.2.0"}}
        (self.work / "market.json").write_text(json.dumps(meta), encoding="utf-8")
        self.run_ok([*PYTHON, self.kit / "tools/pack/market_publish.py", "--metadata", "market.json",
                     "--out", "dist", self.kit / "egg.sypack"], self.work)
        out = self.work / "dist"
        dish = "dish-egg-1.2.0.sypack"
        public = ["shiyun-index.json", "thumb-egg.webp", dish]
        self.assertCountEqual([*public, "shiyun-offline.zip"], [p.name for p in out.iterdir()])
        with zipfile.ZipFile(out / "shiyun-offline.zip") as archive:
            self.assertCountEqual(public, archive.namelist())
            for name in public:
                self.assertEqual((out / name).read_bytes(), archive.read(name))
        status = self.run_ok([*PYTHON, self.kit / CLI, "validate", out / dish], self.work)
        self.assertIn("@teahouse/food-egg 1.2.0", status)

    def test_local_guide_links_and_sections_exist_inside_zip(self):
        with zipfile.ZipFile(self.output) as archive:
            files = archive.namelist()
            for page in (name for name in files if name.endswith(".md")):
                text = archive.read(page).decode("utf-8")
                self.assertNotIn("unittest discover", text)
                for link in re.findall(r"\]\(([^)]+)\)", text):
                    if link.startswith("https://"):
                        continue
                    path, _, section = link.partition("#")
                    target = posixpath.normpath(posixpath.join(posixpath.dirname(page), path)) if path else page
                    with self.subTest(page=page, link=link):
                        if path.endswith("/"):
                            self.assertTrue(any(name.startswith(target + "/") for name in files))
                        else:
                            self.assertIn(target, files)
                        if section:
                            headings = re.findall(r"^#+ (.+)$", archive.read(target).decode("utf-8"), re.M)
                            self.assertIn(section, headings)

    def test_two_file_example_without_site_packages(self):
        guide = (self.kit / "README.md").read_text(encoding="utf-8")
        self.assertNotRegex(guide, r"\.probe\b|试演版|本机测试版")
        for args in [
            "init build/noodles",
            "validate build/noodles",
            "build build/noodles -o build/noodles.sypack",
            "validate build/noodles.sypack",
        ]:
            self.assertIn(".\\shiyun-pack.cmd " + args, guide)
            output = self.run_ok([*PYTHON, "-E", CLI, *args.split()], self.kit)
            self.assertIn("@home/noodles 1.0.0", output)
        if os.name == "nt":
            env = dict(self.env, SHIYUN_PYTHON=sys.executable, PYTHONUTF8="1")
            self.run_ok([self.kit / "shiyun-pack.cmd", "validate", "build/noodles.sypack"], self.kit, env=env)
        with zipfile.ZipFile(self.kit / "build/noodles.sypack") as pack:
            food = "assets/home/food/noodles/food.json"
            self.assertCountEqual(pack.namelist(), ["manifest.json", food])
            for path in ["manifest.json", food]:
                self.assertIn(json.loads(pack.read(path)), [json.loads(block) for block in
                              re.findall(r"~~~json\n(.*?)\n~~~", guide, re.S)])
        for example in ("cuisine", "steamer"):
            self.run_ok([*PYTHON, "-E", CLI, "build", "tools/pack/" + example,
                         "-o", f"build/{example}.sypack"], self.kit)

    @unittest.skipUnless(find_spec("numpy") and find_spec("PIL"), "模板和蛋纹示例需要 NumPy、Pillow")
    def test_compiled_template_and_independent_egg_textures(self):
        self.run_ok([*PYTHON, "tools/pack/templates.py", "build/tea"], self.kit)
        self.run_ok([*PYTHON, CLI, "import", "build/tea/tea-egg.glb", "build/tea/tea-pack", "teahouse:food/egg",
                     "--mobile", "egg", "--layout", "plate=plate-v1", "--layout", "egg=egg-v1"], self.kit)
        self.run_ok([*PYTHON, CLI, "build", "build/tea/tea-pack", "-o", "build/tea.sypack"], self.kit)
        self.run_ok([*PYTHON, "tools/pack/egg_patterns.py", "build/patterns"], self.kit)
        for color in ("red", "mint"):
            result = self.run_ok([*PYTHON, CLI, "validate", f"build/patterns/teahouse-{color}.sypack",
                                  "--against", "build/tea.sypack"], self.kit)
            self.assertEqual(color == "mint", "布局不匹配" in result)

    @unittest.skipUnless(all(find_spec(name) for name in ("numpy", "PIL", "numba")),
                         "独立造模、手机画质和预览示例需要 NumPy、Pillow 和 Numba")
    def test_external_recipe_from_unpacked_sdk_guide(self):
        from PIL import Image

        guide = (self.kit / "tools/pack/SDK.md").read_text(encoding="utf-8")
        project = self.work / "校园 点心"
        project.mkdir()
        # 原样执行作者会复制的文件。项目目录和工具包是兄弟目录，不能借用应用里的原件。
        for name in ("manifest.json", "catalog.json", "make.py"):
            block = re.search(rf"`{re.escape(name)}`\n\n~~~(?:json|python)\n(.*?)\n~~~", guide, re.S)
            self.assertIsNotNone(block, name)
            (project / name).write_text(block[1] + "\n", encoding="utf-8")
        self.run_ok([*PYTHON, "make.py", self.kit], project)
        out = project / "build"
        package = out / "snacks.sypack"
        status = self.run_ok([*PYTHON, self.kit / CLI, "validate", package], project)
        self.assertIn("@campus/snacks 1.0.0", status)
        with zipfile.ZipFile(package) as pack:
            folder = "assets/campus/food/dango/"
            facet = "assets/campus/facet/counter.json"
            tag = "assets/campus/tag/sweets.json"
            self.assertCountEqual(pack.namelist(), [
                "manifest.json", facet, tag, folder + "food.json", folder + "model.tray",
                folder + "lettering.png", folder + "preview.webp",
            ])
            self.assertEqual({"name": "档口"}, json.loads(pack.read(facet)))
            self.assertEqual({"name": "甜品台", "facet": "campus:facet/counter"}, json.loads(pack.read(tag)))
            self.assertEqual({"name": "三色团子", "categories": ["点心"], "tags": ["campus:tag/sweets"]},
                             json.loads(pack.read(folder + "food.json")))
            self.assertEqual((out / "mesh/skewer.tray").read_bytes(), pack.read(folder + "model.tray"))
            self.assertEqual((out / "feast/ink/skewer.png").read_bytes(), pack.read(folder + "lettering.png"))
            for asset in ("lettering.png", "preview.webp"):
                with Image.open(BytesIO(pack.read(folder + asset))) as image:
                    self.assertIsNotNone(image.getchannel("A").getbbox(), asset)
        with (out / "catalog.csv").open(encoding="utf-8", newline="") as report:
            row, = csv.DictReader(report)
        self.assertEqual(("skewer", "campus:food/dango", "TR01"), (row["key"], row["food_id"], row["kind"]))
        self.assertGreater(int(row["triangles"]), 0)
        quality, = json.loads((out / "quality.json").read_text(encoding="utf-8"))
        self.assertEqual("skewer", quality["model"])
        self.assertGreaterEqual(quality["metrics"]["psnr_db"], 40.)
        self.assertLessEqual(quality["metrics"]["color_gt8"], .03)
        self.assertLessEqual(quality["metrics"]["silhouette"], .002)
        self.assertLessEqual(quality["metrics"]["patch_mae"], 12.)


if __name__ == "__main__":
    unittest.main()
