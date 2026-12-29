"""按作者实际用的入口验收；不要求 Android、Blender 或生成的舞台资源。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile


CLI = Path(__file__).with_name("cli.py")
FOOD = "assets/home/food/noodles/food.json"


class PackTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.src = base / "家常 面"
        self.pack = base / "第一包.sypack"

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", "-X", "utf8", CLI, *args],
                              capture_output=True, encoding="utf-8")
        self.assertEqual(0 if ok else 1, proc.returncode, proc.stderr)
        return proc.stdout if ok else proc.stderr

    def test_first_two_files_go_straight_to_the_zip_root(self):
        self.cli("init", self.src)
        self.cli("validate", self.src)
        self.cli("build", self.src, "-o", self.pack)
        self.assertIn("@home/noodles", self.cli("validate", self.pack))
        with zipfile.ZipFile(self.pack) as z:
            self.assertCountEqual(["manifest.json", FOOD], z.namelist())
            self.assertEqual({"name": "葱油拌面"}, json.loads(z.read(FOOD)))
            manifest = json.loads(z.read("manifest.json"))
            self.assertEqual(1, manifest["format"])
            self.assertEqual("1.0.0", manifest["version"])
            self.assertTrue(manifest["authors"])

    def test_bad_sources_never_replace_a_previously_built_pack(self):
        self.cli("init", self.src)
        self.pack.write_bytes(b"previous")
        for path, content, cause in [
            ("manifest.json", None, "manifest.json"),
            ("manifest.json", '{"format":2}', "format"),
            ("manifest.json", '{"format":1,"id":"@Home/food"}', "id"),
            ("manifest.json", '{"format":1,"format":1}', "重复"),
            (FOOD, '{"name":"面","chance":5}', "chance"),
            (FOOD, '{"name":"\\u200b"}', "name"),
            (FOOD, '{"name":"面","tags":["辣"]}', "tags"),
            (FOOD, " " * 65537, "64"),
            ("assets/home/food/NOODLES_2/food.json", "{}", "NOODLES"),
            ("assets/home/food/noodles/preview.webp", "bad", "preview.webp"),
            ("main.py", "print()", "main.py"),
        ]:
            with self.subTest(path=path, cause=cause):
                file = self.src / path
                original = file.read_bytes() if file.exists() else None
                file.parent.mkdir(parents=True, exist_ok=True)
                if content is None:
                    file.unlink()
                else:
                    file.write_text(content, encoding="utf-8")
                try:
                    error = self.cli("build", self.src, "-o", self.pack, ok=False)
                    self.assertIn(path, error.replace("\\", "/"))
                    self.assertIn(cause, error)
                    self.assertEqual(b"previous", self.pack.read_bytes())
                finally:
                    if original is None:
                        file.unlink()
                    else:
                        file.write_bytes(original)

    def test_archive_structure_is_checked_before_install(self):
        self.cli("init", self.src)
        manifest = (self.src / "manifest.json").read_bytes()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            for name, detail in [("manifest.json", "重复"), ("../bad.json", "../bad.json"),
                                 ("menu.json", "menu.json"), ("a\\b", "a/b")]:
                with self.subTest(name=name):
                    with zipfile.ZipFile(self.pack, "w") as z:
                        z.writestr("manifest.json", manifest)
                        z.writestr(name, b"x")
                    self.assertIn(detail, self.cli("validate", self.pack, ok=False))
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("manifest.json", manifest)
        archive = self.pack.read_bytes()
        local_crc = bytearray(archive)
        local_crc[14] ^= 1
        for bad in (archive[:-8], archive * 2, archive + b"trash",
                    archive.replace(b"home", b"h0me"), archive.replace(b"manifest", b"maniTest", 1),
                    local_crc):
            self.pack.write_bytes(bad)
            self.cli("validate", self.pack, ok=False)

    def test_picture_and_asset_only_pack_are_both_valid_but_oversized_pixels_are_not(self):
        from PIL import Image
        self.cli("init", self.src)
        picture = (self.src / FOOD).with_name("preview.webp")
        Image.new("RGB", (32, 32), "red").save(picture)
        self.cli("build", self.src, "-o", self.pack)
        (self.src / FOOD).unlink()
        self.cli("validate", self.src)
        Image.new("RGB", (2049, 1), "green").save(picture)
        self.assertIn("2048", self.cli("build", self.src, "-o", self.pack, ok=False))
