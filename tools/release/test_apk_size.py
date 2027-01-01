"""只造小型 ZIP 验证实际计量，不运行 Android 工具链。"""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import apk_size


class ApkSizeTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def apk(self, *items, name="餐 桌.apk"):
        path = self.root / name
        with ZipFile(path, "w") as archive:
            archive.comment = b"not part of any entry"
            for key, payload in items:
                archive.writestr(key, payload, ZIP_DEFLATED if key.endswith(".dex") else ZIP_STORED)
        return path

    def test_count_stored_bytes_and_original_sizes_without_repacking_or_unpacking_base(self):
        pack = io.BytesIO()
        with ZipFile(pack, "w", ZIP_DEFLATED) as archive:
            archive.writestr("dishes/menu", b"B" * 2048)
        base = pack.getvalue()
        apk = self.apk(("classes.dex", b"A" * 4096), ("classes2.dex", b"code"),
                       ("lib/arm64-v8a/librender.so", b"arm"), ("lib/x86_64/librender.so", b"x86!"),
                       ("assets/packs/base.sypack", base), ("assets/packs/more.sypack", b"other"),
                       ("META-INF/CERT.RSA", b"sig"), ("META-INF/services/example", b"svc"),
                       ("assets/classes.dex.txt", b"txt"))
        original = apk.read_bytes()
        result = apk_size.measure(apk)
        self.assertEqual(original, apk.read_bytes())
        self.assertEqual(len(original), result["apk_bytes"])
        # 第一个本地文件头偏移 18 是实际压缩字节数，与解压前后的内容无关。
        compressed = int.from_bytes(original[18:22], "little")
        self.assertLess(compressed, 4096)
        self.assertEqual(9, len(result["entries"]))
        first = result["entries"][0]
        self.assertEqual(("classes.dex", compressed, 4096),
                         (first["path"], first["stored_bytes"], first["raw_bytes"]))
        groups = result["groups"]
        self.assertEqual(2, groups["dex"]["count"])
        self.assertEqual(4100, groups["dex"]["raw_bytes"])
        self.assertEqual(7, groups["native"]["stored_bytes"])
        self.assertEqual(3, groups["native"]["parts"]["arm64-v8a"]["stored_bytes"])
        self.assertEqual(4, groups["native"]["parts"]["x86_64"]["stored_bytes"])
        self.assertEqual(len(base), groups["base_pack"]["stored_bytes"])
        self.assertEqual(len(base), groups["base_pack"]["raw_bytes"])
        self.assertEqual(3, groups["v1_signing"]["stored_bytes"])
        self.assertEqual(5, groups["other_packs"]["parts"]["more.sypack"]["stored_bytes"])
        self.assertEqual(6, groups["other"]["stored_bytes"])
        self.assertEqual(4121 + len(base), result["raw_bytes"])
        for key in ("stored_bytes", "raw_bytes"):
            self.assertEqual(result[key], sum(entry[key] for entry in result["entries"]))
            self.assertEqual(result[key], sum(group[key] for group in groups.values()))
        self.assertGreater(result["overhead_bytes"], 0)
        self.assertEqual(len(original), result["stored_bytes"] + result["overhead_bytes"])

    def test_theme_packs_are_separate_from_the_base_even_against_a_single_pack_apk(self):
        old = self.apk(("assets/packs/base.sypack", b"old base"), name="旧单包.apk")
        new = self.apk(("assets/packs/base.sypack", b"home"),
                       ("assets/packs/drinks-soups.sypack", b"tea"),
                       ("assets/packs/western.sypack", b"burger"),
                       ("assets/packs/extra.sypack", b"other"))
        data = apk_size.report(new, old)
        # 此处对账的是两份历史包。按当前发行规则，旧包仍逐项计量，但不再能作为候选。
        self.assertFalse(data["passed"])
        self.assertEqual(4, data["current"]["issue_count"])
        self.assertEqual(1, data["baseline"]["issue_count"])
        for key, size, before in [("base_pack", 4, 8), ("drinks_soups_pack", 3, 0),
                                  ("western_pack", 6, 0), ("other_packs", 5, 0)]:
            self.assertEqual(size, data["current"]["groups"][key]["stored_bytes"])
            self.assertEqual(before, data["baseline"]["groups"][key]["stored_bytes"])
        self.assertEqual(18, data["current"]["stored_bytes"])
        table = apk_size.markdown(data)
        self.assertRegex(table, r"食运家常[^\n]*\| -4 \|")
        self.assertRegex(table, r"饮品与汤[^\n]*\| \+3 \|")
        self.assertRegex(table, r"西餐[^\n]*\| \+6 \|")

    def test_other_packs_are_accounted_by_filename_even_if_only_in_the_baseline(self):
        old = self.apk(("assets/packs/retired.sypack", b"old"), name="前版.apk")
        new = self.apk(("assets/packs/seasonal.sypack", b"more"),
                       ("assets/packs/breakfast.sypack", b"egg"))
        data = apk_size.report(new, old)
        self.assertFalse(data["passed"])
        self.assertEqual(2, data["current"]["issue_count"])
        packs = data["current"]["groups"]["other_packs"]
        self.assertEqual(7, packs["stored_bytes"])
        self.assertEqual({"seasonal.sypack", "breakfast.sypack"}, set(packs["parts"]))
        table = apk_size.markdown(data)
        self.assertRegex(table, r"retired\.sypack[^\n]*\| -3 \|")
        self.assertRegex(table, r"seasonal\.sypack[^\n]*\| \+4 \|")

    def test_market_size_is_only_featured_archives_previews_and_index_not_stage(self):
        old = self.apk(("assets/packs/base.sypack", b"base"), name="旧单包.apk")
        new = self.apk(("assets/market/dish-egg-1.0.0.sypack", b"egg"),
                       ("assets/market/dish-soy_milk-1.0.1.sypack", b"milk"),
                       ("assets/market/thumb-coffee.webp", b"coffee"),
                       ("assets/market/thumb-egg.webp", b"egg"),
                       ("assets/market/shiyun-index.json", b"index"),
                       ("assets/stage/market/stalls.json", b"stall"))
        data = apk_size.report(new, old)
        self.assertTrue(data["passed"])
        self.assertEqual(0, self.run_cli(new, "--baseline", old, "--check")[0])
        groups = data["current"]["groups"]
        self.assertEqual(5, groups["stage"]["stored_bytes"])
        market = groups["market"]
        self.assertEqual(21, market["stored_bytes"])
        self.assertEqual(5, market["count"])
        self.assertEqual(0, data["baseline"]["groups"]["market"]["stored_bytes"])
        self.assertNotIn("migration", market["parts"])
        for key, size in [("featured", 7), ("previews", 9), ("index", 5)]:
            self.assertEqual(size, market["parts"][key]["stored_bytes"])
        table = apk_size.markdown(data)
        self.assertRegex(table, r"餐品市场[^\n]*\| \+21 \|")
        self.assertRegex(table, r"食运家常[^\n]*\| -4 \|")
        self.assertNotIn("迁移", table)
        for label in ("精选", "缩略图", "目录"):
            self.assertIn(label, table)

    def test_three_meals_separate_old_frames_from_audio_and_reusable_art(self):
        apk = self.apk(("assets/sparrow/frames/000.jpg", b"aaa"),
                       ("assets/sparrow/frames/001.jpg", b"bb"),
                       ("assets/sparrow/mix.ogg", b"mix"),
                       ("assets/sparrow/parts/veil.webp", b"veil"),
                       ("assets/sparrow/rail.bin", b"rail"),
                       ("assets/noon/room258.jpg", b"view"),
                       ("assets/noon/glaze20.jpg", b"glaze"),
                       ("assets/noon/effects.ogg", b"effects"),
                       ("assets/fold/frames/299.jpg", b"cccc"),
                       ("assets/fold/cover.bin", b"cover"),
                       ("assets/fold/music.ogg", b"music"),
                       ("assets/fold/paper.bin", b"paper"),
                       ("assets/folded/frames/elsewhere", b"x"))
        result = apk_size.measure(apk)
        groups = result["groups"]
        for scene, total, parts in [
            ("sparrow", 16, {"frames": 5, "audio": 3, "scene": 8}),
            ("noon", 16, {"frames": 0, "audio": 7, "scene": 9}),
            ("fold", 19, {"frames": 4, "audio": 5, "cover": 5, "scene": 5}),
        ]:
            with self.subTest(scene=scene):
                self.assertEqual(total, groups[scene]["stored_bytes"])
                self.assertEqual(parts, {k: v["stored_bytes"] for k, v in groups[scene]["parts"].items()})
        self.assertEqual(2, groups["sparrow"]["parts"]["frames"]["count"])
        self.assertEqual(1, groups["other"]["stored_bytes"])
        self.assertEqual(["assets/sparrow/frames/000.jpg", "assets/sparrow/frames/001.jpg",
                          "assets/fold/frames/299.jpg", "assets/fold/cover.bin"],
                         [e["path"] for e in result["entries"] if e["issue"]])

    def test_legacy_stage_does_not_include_live_market_or_meal_controls(self):
        home = ["assets/stage/assets.glb", "assets/stage/market/atbreakfast.glb",
                "assets/stage/market/stalls.json", "assets/stage/market/willow.webp",
                "assets/stage/grain.rgba", "assets/materials/canal.filamat",
                "assets/materials/black.filamat", "assets/materials/breath.filamat",
                "assets/materials/passage.filamat", "assets/materials/vessel.filamat"]
        old = ["assets/stage/acting/acting.bin", "assets/stage/acting/shell.glb",
               "assets/stage/lettering.bin", "assets/stage/cloud.rgba", "assets/stage/lane.glb",
               "assets/stage/bankField.rgba", "assets/materials/special.filamat"]
        extras = ["assets/animatic/board.bin", "assets/triptych/hand.png", "res/raw/plunge.ogg",
                  "res/raw/board_mix.ogg", "assets/feast/mesh/egg.tray", "assets/feast/catalog/egg.png"]
        keep = ["assets/feast/lacquer.jpg", "assets/feast/ink/book.png", "assets/feast/tap.wav",
                "assets/sparrow/frames/", "assets/fold/paper.webp", "assets/market/shiyun-index.json"]
        apk = self.apk(*[(path, b"x") for path in home + old + extras + keep],
                       ("assets/fold/reel.MP4", b"movie"))
        result = apk_size.measure(apk)
        stage = result["groups"]["stage"]
        self.assertEqual(len(home + old), stage["stored_bytes"])
        self.assertEqual(len(home), stage["parts"]["home"]["stored_bytes"])
        self.assertEqual(len(old), stage["parts"]["legacy"]["stored_bytes"])
        self.assertEqual(len(extras), result["groups"]["screening"]["stored_bytes"])
        self.assertCountEqual(old + extras + ["assets/fold/reel.MP4"],
                              [e["path"] for e in result["entries"] if e["issue"]])

    def run_cli(self, apk, *options):
        with redirect_stdout(io.StringIO()) as output:
            code = apk_size.main([str(apk), *map(str, options)])
        return code, output.getvalue()

    def test_compare_old_and_new_actual_files_including_removed_abis_and_overhead(self):
        old = self.apk(("lib/x86_64/librender.so", b"old"),
                       ("assets/sparrow/frames/000.jpg", b"picture"),
                       ("assets/sparrow/frames/001.jpg", b"picture"),
                       ("assets/stage/cloud.rgba", b"cloud"), name="旧版.apk")
        new = self.apk(("lib/arm64-v8a/librender.so", b"arm"),
                       ("assets/sparrow/parts/veil.webp", b"veil"))
        before = (old.read_bytes(), new.read_bytes())
        path = self.root / "本地 报告" / "size.json"
        code, table = self.run_cli(new, "--baseline", old, "--json", path)
        self.assertEqual(0, code)
        self.assertEqual(before, (old.read_bytes(), new.read_bytes()))
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(83886080, data["budget_bytes"])
        self.assertEqual(len(before[1]), data["current"]["apk_bytes"])
        self.assertEqual(len(before[0]), data["baseline"]["apk_bytes"])
        diff = len(before[1]) - len(before[0])
        self.assertEqual(diff, data["delta_bytes"])
        self.assertEqual(3, data["baseline"]["issue_count"])
        self.assertEqual(0, data["current"]["issue_count"])
        self.assertIn(f"净变化 {diff} B", table)
        self.assertIn("候选禁带路径：0 项", table)
        self.assertNotIn("## 候选禁带路径：0 项", table)
        self.assertIn("assets/sparrow/frames/：2 项，14 B", table)
        for label in (old.name, new.name, "arm64-v8a", "x86_64", "早餐", "午餐", "晚餐",
                      "序列帧", "音轨", "签名块", "压缩前", "80 MiB", str(diff)):
            self.assertIn(label, table)
        self.assertRegex(table, r"序列帧[^\n]*\| -14 \|")
        self.assertRegex(table, r"x86_64[^\n]*\| -3 \|")

    def test_check_is_explicit_and_uses_exact_candidate_bytes_not_displayed_mib(self):
        new = self.apk(("assets/fold/paper.webp", b"paper"))
        old = self.apk(("assets/sparrow/frames/000.jpg", b"x" * 50), name="旧版.apk")
        path = self.root / "size.json"
        size = new.stat().st_size
        # 用小预算跨越 1 B 边界，避免为测试落盘 80 MiB 或改写实际 APK。
        with patch.object(apk_size, "BUDGET_BYTES", size):
            self.assertEqual(0, self.run_cli(new, "--baseline", old, "--check")[0])
        with patch.object(apk_size, "BUDGET_BYTES", size - 1):
            code, table = self.run_cli(new)
            self.assertEqual(0, code)
            self.assertIn("超出 1 B", table)
            self.assertEqual(1, self.run_cli(new, "--check", "--json", path)[0])
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertFalse(data["passed"])
            self.assertEqual(size, data["current"]["apk_bytes"])

    def test_small_apk_still_reports_each_kind_of_residue_before_optional_gate(self):
        for key in ("assets/fold/cover.bin", "assets/sparrow/frames/002.jpg",
                    "assets/packs/base.sypack", "assets/packs/extra.sypack", "assets/market/shiyun-offline.zip",
                    "assets/market/base.sypack", "assets/legacy/base.sypack", "assets/legacy/old.tray",
                    "assets/other/western.sypack", "assets/shiyun-offline.zip", "assets/market/legacy.json",
                    "assets/triptych/music.ogg", "assets/stage/acting/acting.bin", "assets/fold/show.webm"):
            with self.subTest(key=key):
                path = self.root / "size.json"
                apk = self.apk((key, b"x"))
                code, table = self.run_cli(apk, "--json", path)
                self.assertEqual(0, code)
                self.assertIn(key.split("/002.jpg")[0], table)
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(key, data["current"]["entries"][0]["path"])
                self.assertFalse(data["passed"])
                self.assertEqual((1, table), self.run_cli(apk, "--check"))

    def test_report_cannot_overwrite_either_input_and_rejects_unreadable_zip(self):
        new = self.apk(("classes.dex", b"new"))
        old = self.apk(("classes.dex", b"old"), name="旧版.apk")
        broken = self.root / "损坏.apk"
        broken.write_bytes(b"not a zip")
        path = self.root / "size.json"
        before = new.read_bytes(), old.read_bytes()
        for candidate, baseline, output in [(new, old, new), (new, old, old),
                                             (broken, old, path), (new, broken, path)]:
            with self.subTest(candidate=candidate, output=output), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exc:
                    self.run_cli(candidate, "--baseline", baseline, "--json", output)
                self.assertEqual(2, exc.exception.code)
                self.assertEqual(before, (new.read_bytes(), old.read_bytes()))
                self.assertFalse(path.exists())

    def test_impossible_entry_total_is_not_reported_as_negative_overhead(self):
        apk = self.apk(("resources.arsc", b"res"))
        blob = bytearray(apk.read_bytes())
        # 目录仍能读取，但其中声明的储存大小已超过整个文件。
        size = blob.index(b"PK\x01\x02") + 20
        blob[size:size + 4] = (len(blob) + 1).to_bytes(4, "little")
        apk.write_bytes(blob)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
            self.run_cli(apk)
        self.assertEqual(2, exc.exception.code)
