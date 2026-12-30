"""在仓库外解开开发者工具包，按制作者实际使用的路径造包。"""
from importlib.util import find_spec
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT = Path(__file__).resolve().parents[2]
BUILDER = ROOT / "tools/release/creator_kit.py"
PYTHON = [sys.executable, "-B", "-X", "utf8"]
CLI = "tools/pack/cli.py"


class CreatorKitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.output = self.work / "交付 目录/shiyun-pack-kit-v1.0.0.zip"
        self.kit = self.work / "解开 工具包"
        self.run_ok([*PYTHON, "-E", "-S", BUILDER, "--output", self.output], self.work)
        with zipfile.ZipFile(self.output) as archive:
            archive.extractall(self.kit)

    def run_ok(self, command, cwd, **kwargs):
        result = subprocess.run(command, cwd=cwd, capture_output=True, encoding="utf-8", **kwargs)
        self.assertEqual(0, result.returncode, f"{command}\n{result.stdout}\n{result.stderr}")
        return result.stdout + result.stderr

    def test_repeatable_and_only_creator_files(self):
        second = self.work / "再打一次.zip"
        self.run_ok([*PYTHON, BUILDER, "--output", second], self.work)
        self.assertEqual(self.output.read_bytes(), second.read_bytes())
        with zipfile.ZipFile(second) as archive:
            self.assertEqual({(1980, 1, 1, 0, 0, 0)}, {item.date_time for item in archive.infolist()})
            self.assertCountEqual(archive.namelist(), [
                "README.md", "shiyun-pack.cmd", "tools/art/requirements.txt",
                "tools/art/players/check.py", "tools/art/players/export.py",
                "tools/breakfast/kitchen.py", "tools/breakfast/recipes.py", "tools/breakfast/tray_mesh.py",
                *("tools/pack/" + name for name in (
                    "cli.py", "sypack.py", "glb.py", "tray_model.py", "templates.py", "egg_patterns.py",
                    "MODEL.md", "TEXTURES.md", "LABELS.md",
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
            pins = archive.read("tools/art/requirements.txt").decode().splitlines()
            self.assertEqual(["numpy", "pillow"], sorted(line.split("==")[0].lower() for line in pins))
            self.assertTrue(set(pins) <= set((ROOT / "tools/art/requirements.txt").read_text().splitlines()))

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
            output = self.run_ok([*PYTHON, "-E", "-S", CLI, *args.split()], self.kit)
            self.assertIn("@home/noodles 1.0.0", output)
        if os.name == "nt":
            env = dict(os.environ, SHIYUN_PYTHON=sys.executable, PYTHONUTF8="1")
            self.run_ok([self.kit / "shiyun-pack.cmd", "validate", "build/noodles.sypack"], self.kit, env=env)
        with zipfile.ZipFile(self.kit / "build/noodles.sypack") as pack:
            food = "assets/home/food/noodles/food.json"
            self.assertCountEqual(pack.namelist(), ["manifest.json", food])
            for path in ["manifest.json", food]:
                self.assertIn(json.loads(pack.read(path)), [json.loads(block) for block in
                              re.findall(r"~~~json\n(.*?)\n~~~", guide, re.S)])
        for example in ("cuisine", "steamer"):
            self.run_ok([*PYTHON, "-E", "-S", CLI, "build", "tools/pack/" + example,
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


if __name__ == "__main__":
    unittest.main()
