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

    def test_build_has_stable_file_order_and_no_wall_clock_metadata(self):
        self.cli("init", self.src)
        for key in ("zongzi", "bao"):
            extra = self.src / FOOD.replace("noodles", key)
            extra.parent.mkdir()
            extra.write_text('{"name":"点心"}', encoding="utf-8")
        self.cli("build", self.src, "-o", self.pack)
        with zipfile.ZipFile(self.pack) as z:
            self.assertEqual([FOOD.replace("noodles", key) for key in ("bao", "noodles", "zongzi")],
                             [p for p in z.namelist() if p.endswith("/food.json")])
            self.assertEqual({(1980, 1, 1, 0, 0, 0)}, {info.date_time for info in z.infolist()})
            self.assertTrue(all(info.compress_type == zipfile.ZIP_DEFLATED for info in z.infolist()))
        other = self.pack.with_name("再打一次.sypack")
        self.cli("build", self.src, "-o", other)
        self.assertEqual(self.pack.read_bytes(), other.read_bytes())

    def test_independent_tag_pack_can_reference_food_from_another_pack(self):
        self.cli("init", self.src)
        (self.src / FOOD).unlink()
        assets = {
            "facet/cuisine": {"name": "菜系"},
            "tag/cantonese": {"name": "粤菜", "facet": "china:facet/cuisine"},
            "bindings/dim_sum": {"china:tag/cantonese": ["shiyun:food/har_gow"]},
        }
        for key, fields in assets.items():
            file = self.src / f"assets/china/{key}.json"
            file.parent.mkdir(parents=True)
            file.write_text(json.dumps(fields), encoding="utf-8")
        self.cli("build", self.src, "-o", self.pack)
        self.cli("validate", self.pack)
        with zipfile.ZipFile(self.pack) as z:
            self.assertEqual(set(z.namelist()), {"manifest.json", *(f"assets/china/{key}.json" for key in assets)})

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
            ("assets/c/facet/x.json", '{"name":"菜系","p":1}', "未知"),
            ("assets/c/tag/x.json", '{"name":"粤菜","facet":"菜系"}', "facet"),
            ("assets/c/tag/x.json", '{"name":"粤菜","facet":"c:tag/x"}', "facet"),
            ("assets/c/bindings/x.json", '{"粤菜":[]}', "标签 ID"),
            ("assets/c/bindings/x.json", '{"c:tag/x":["c:tag/y"]}', "餐品 ID"),
            ("assets/c/bindings/x.json", '{"c:tag/x":"c:food/bean"}', "数组"),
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
                                 ("menu.json", "menu.json"), ("a/b", "a/b")]:
                with self.subTest(name=name):
                    with zipfile.ZipFile(self.pack, "w") as z:
                        z.writestr("manifest.json", manifest)
                        z.writestr(name, b"x")
                    self.assertIn(detail, self.cli("validate", self.pack, ok=False))
        # Windows 的 writestr 会把反斜杠改成 /。直接在本地头与中央目录中写入同一原始名称。
        with zipfile.ZipFile(self.pack, "w") as z:
            z.writestr("manifest.json", manifest)
            z.writestr("dir/file", b"x")
        archive = self.pack.read_bytes()
        self.assertEqual(2, archive.count(b"dir/file"))
        self.pack.write_bytes(archive.replace(b"dir/file", b"dir\\file"))
        self.assertIn("dir\\file", self.cli("validate", self.pack, ok=False))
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
