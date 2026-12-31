"""只给作者工具和框架字模各自必需的文件，禁止从应用的配方或舞台借依赖。"""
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

from PIL import Image, ImageFont


TOOLS = Path(__file__).resolve().parents[1]


class LetteringTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        # 常规 CI 不安装楷体。显式指定 Pillow 内置字体，仍走真实的字形测量和栅格化。
        self.font = self.root / "测试字体.ttf"
        self.font.write_bytes(ImageFont.load_default(106).font_bytes)
        env = patch.dict(os.environ, SHIYUN_CALLIGRAPHY=str(self.font))
        env.start()
        self.addCleanup(env.stop)

    def test_only_requested_glyphs_with_white_ink_and_transparent_margin(self):
        from lettering import render_labels
        labels = {"toast": "Toast", "bean": "Soy"}
        render_labels(self.root, labels)
        ink = self.root / "feast/ink"
        self.assertCountEqual([p.name for p in ink.iterdir()], ["toast.png", "bean.png"])
        font = ImageFont.truetype(self.font, 106)
        for key, text in labels.items():
            with Image.open(ink / f"{key}.png") as image:
                left, top, right, bottom = font.getbbox(text)
                self.assertEqual(("PNG", "RGBA"), (image.format, image.mode))
                self.assertEqual((right-left+12, bottom-top+12), image.size)
                self.assertEqual(((255, 255),) * 3 + ((0, 255),), image.getextrema())
                self.assertEqual(0, image.getpixel((0, 0))[3])

    def test_keys_cannot_write_outside_ink_or_leave_a_partial_batch(self):
        from lettering import render_labels
        for bad in ("../escape", r"..\escape"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                render_labels(self.root, {"toast": "Toast", bad: "Soy"})
        self.assertEqual([], list(self.root.rglob("*.png")))

    def stage(self, folder, *names):
        target = self.root / "tools" / folder
        target.mkdir(parents=True)
        for script in (TOOLS / folder).glob("*.py"):
            if script.name in names:
                shutil.copyfile(script, target / script.name)
        return target

    def test_buttons_and_single_need_no_menu(self):
        self.stage("pack", "lettering.py")
        cli = self.stage("breakfast", "feast_type.py") / "feast_type.py"
        for out, args, keys in [
            ("controls", ["--buttons-only"], "home wall menu open accept again mix book mark finish"),
            ("single", ["custom", "Bread"], "custom"),
        ]:
            subprocess.run([sys.executable, "-B", cli, out, *args], cwd=self.root, check=True)
            ink = self.root / out / "feast/ink"
            self.assertCountEqual([p.name for p in ink.iterdir()], [f"{key}.png" for key in keys.split()])

    def test_original_ink_entry_uses_locked_foods_without_importing_recipes(self):
        self.stage("pack", "lettering.py")
        cli = self.stage("breakfast", "feast_type.py") / "feast_type.py"
        lock = self.root / "art/official.lock.json"
        lock.parent.mkdir()
        rows = [{"model":"tea_egg", "name":"Egg"}, {"model":"braise", "name":"Dinner"}]
        lock.write_text(json.dumps({"catalog":{"foods":rows}}), encoding="utf-8")
        subprocess.run([sys.executable, "-B", cli, "signs"], cwd=self.root, check=True)
        names = {p.stem for p in (self.root / "signs/feast/ink").glob("*.png")}
        self.assertIn("tea_egg", names)
        self.assertIn("open", names)
        self.assertNotIn("braise", names)  # 晚餐题字随独立食器交付

    def test_templates_use_only_creator_shapes_and_keep_the_original_meshes(self):
        pack = self.stage("pack", "templates.py", "template_shapes.py")
        self.stage("breakfast", "kitchen.py", "tray_core.py")
        shutil.copytree(TOOLS / "pack/example", pack / "example")
        subprocess.run([sys.executable, "-B", pack / "templates.py", "tea"], cwd=self.root, check=True)
        tea = self.root / "tea"
        self.assertCountEqual([p.name for p in tea.iterdir()], ["plate.glb", "bowl.glb", "tea-egg.glb", "tea-pack"])
        data = (tea / "tea-egg.glb").read_bytes()
        size, = struct.unpack_from("<I", data, 12)
        doc = json.loads(data[20:20+size])
        meshes = {}
        for mesh in doc["meshes"]:
            primitive, = mesh["primitives"]
            count = doc["accessors"][primitive["attributes"]["POSITION"]]["count"]
            meshes[mesh["name"]] = count, doc["accessors"][primitive["indices"]]["count"]
        self.assertEqual({"plate": (4062, 7776*3), "egg": (3967, 7520*3)}, meshes)
