"""只发蛋纹的包：制作者能在电脑上先看出布局不匹配，不阻止家人导入。"""
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image


CLI = Path(__file__).with_name("cli.py")
DIR = "assets/teahouse/food/egg/"
EGG = DIR + "textures/egg.png"


class LayoutsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.src = self.out / "蛋纹"
        (self.src / EGG).parent.mkdir(parents=True)
        Image.new("RGB", (8, 8), "red").save(self.src / EGG)
        self.manifest = dict(format=1, name="红曲", id="@tea/red", version="1.0.0", authors=["家人"])

    def write(self, layouts):
        (self.src / "manifest.json").write_text(json.dumps(dict(self.manifest, textureLayouts=layouts)),
                                                encoding="utf-8")

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, "-B", "-X", "utf8", CLI, *args],
                           capture_output=True, encoding="utf-8")
        self.assertEqual(0 if ok else 1, p.returncode, p.stderr)
        return p.stdout + p.stderr

    def test_valid_texture_only_pack_can_be_checked_against_another_model(self):
        self.write({EGG: "egg-v2"})
        pack = self.out / "red.sypack"
        self.cli("build", self.src, "-o", pack)
        self.assertNotIn("不匹配", self.cli("validate", pack))
        base = self.out / "base"
        (base / DIR).mkdir(parents=True)
        (base / "manifest.json").write_text(json.dumps(dict(self.manifest, id="@tea/base")), encoding="utf-8")
        vertices = b"".join(struct.pack("<14f", x, 0., .5 if x else -.5, 0, 1, 0,
                                       1, .9, .8, .3, .88, 0, x+.5, .6) for x in (-.5, 0., .5))
        model = struct.pack("<4sIII", b"TR02", 3, 3, 1) + vertices + struct.pack("<3I", 0, 1, 2)
        slot = struct.pack("<IBBB", 3, 3, 6, 1) + b"eggegg-v1"
        (base / DIR / "model.tray").write_bytes(model + slot)
        output = self.cli("validate", pack, "--against", base)
        for detail in ("@tea/red", EGG, "@tea/base", "egg-v1", "egg-v2", "不匹配"):
            self.assertIn(detail, output)
        self.write({EGG: "egg-v1"})
        self.assertNotIn("不匹配", self.cli("validate", self.src, "--against", base))
        self.write({})
        self.assertNotIn("不匹配", self.cli("validate", self.src, "--against", base))
        # 合法命名空间也能叫 textures；不能在第一段同名目录就截断餐品路径。
        (self.src / "assets/teahouse").rename(self.src / "assets/textures")
        (base / "assets/teahouse").rename(base / "assets/textures")
        alternate = EGG.replace("teahouse", "textures")
        self.write({alternate: "egg-v2"})
        self.assertIn(alternate, self.cli("validate", self.src, "--against", base))

    def test_layout_labels_cannot_borrow_a_file_from_another_pack_or_use_the_wrong_path(self):
        for value in ([], {"egg.png": "a"}, {DIR + "textures/plate.png": "a"},
                      {DIR + "lettering.png": "a"}, {EGG: 3}, {EGG: ""}, {EGG: " 前"},
                      {EGG: "a\nb"}, {EGG: "纹"*86}):
            with self.subTest(value=value):
                self.write(value)
                error = self.cli("validate", self.src, ok=False)
                self.assertIn("manifest.json", error)
                self.assertIn("textureLayouts", error)
        self.write({EGG: "纹"*85})
        self.cli("validate", self.src)

    def test_demo_archives_only_change_the_target_egg_and_include_an_incompatible_example(self):
        script = CLI.with_name("egg_patterns.py")
        output = self.out / "例子"
        subprocess.run([sys.executable, "-B", "-X", "utf8", script, output], check=True)
        for scope in ("teahouse", "shiyun"):
            manifests = []
            for name in ("red", "mint", "gold"):
                with zipfile.ZipFile(output / f"{scope}-{name}.sypack") as pack:
                    target = f"assets/{scope}/food/egg/textures/egg.png"
                    self.assertCountEqual(["manifest.json", target], pack.namelist())
                    info = json.loads(pack.read("manifest.json"))
                    layout = "egg-v2" if name == "mint" else "egg-v1"
                    self.assertEqual({target: layout}, info["textureLayouts"])
                    with Image.open(pack.open(target)) as image:
                        self.assertGreater(image.width, 256)
                        self.assertGreater(max(b - a for a, b in image.getextrema()), 80)
                    manifests.append(info)
            red, mint, gold = manifests
            self.assertEqual(red["id"], gold["id"])
            self.assertNotEqual(red["version"], gold["version"])
            self.assertNotEqual(red["id"], mint["id"])
