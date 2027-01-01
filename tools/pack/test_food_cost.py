"""只用内存 ZIP 验证成品预算，不依赖烘焙原件。"""
from io import BytesIO
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

import food_cost


class FoodCostTest(unittest.TestCase):
    def test_unpack_warning_includes_shared_files_and_stops_at_the_format_limit(self):
        mib = 1024 * 1024
        with ZipFile(BytesIO(), "w", ZIP_DEFLATED) as pack:
            pack.writestr("manifest.json", b"{}")
            pack.writestr("assets/campus/food/pie/model.tray", b"mesh")
            # 用 ZIP 元数据模拟大包；压缩字节不变，共享清单的两字节也算入解压总量。
            model = pack.getinfo("assets/campus/food/pie/model.tray")
            model.file_size = 96 * mib - 3
            self.assertIsNone(food_cost.check_unpacked(pack, "snacks.sypack"))
            for total in (96 * mib, 96 * mib + 1, 128 * mib):
                with self.subTest(total=total):
                    model.file_size = total - 2
                    notice = food_cost.check_unpacked(pack, "snacks.sypack")
                    for part in ("预警", "snacks.sypack", "解压", f"{total} B", "96 MiB", "128 MiB"):
                        self.assertIn(part, notice)
            model.file_size = 128 * mib - 1
            with self.assertRaisesRegex(ValueError, "snacks.sypack.*128 MiB"):
                food_cost.check_unpacked(pack, "snacks.sypack")

    def test_exceptions_are_opt_in_for_the_current_collection_only(self):
        with self.assertRaisesRegex(ValueError, "braise.*50000"):
            food_cost.check_faces({"braise": 50001})
        with self.assertRaisesRegex(ValueError, "egg.*850 KiB"):
            food_cost.check({"egg": 850*1024 + 1, "another": 1}, 900*1024)

    def test_triangle_limits_apply_even_to_highly_compressible_meshes(self):
        limits = {"large_pie": 72000}
        food_cost.check_faces({"new_food": 50000, "large_pie": 72000}, special_faces=limits)
        with self.assertRaisesRegex(ValueError, "new_food.*50001"):
            food_cost.check_faces({"new_food": 50001, "pie": 21888}, special_faces=limits)
        with self.assertRaisesRegex(ValueError, "large_pie.*72001"):
            food_cost.check_faces({"large_pie": 72001}, special_faces=limits)

    def test_counts_compressed_files_at_any_depth_by_exact_food_id(self):
        rows = [{"model": "custard_tart", "id": "pie"}, {"id": "pie_roll"}]
        pie = "assets/campus/food/pie/"
        data = BytesIO()
        with ZipFile(data, "w") as pack:
            pack.writestr("manifest.json", b"{}")
            pack.writestr("assets/campus/tag/pie.json", b"tag")
            pack.writestr("assets/home/food/pie/model.tray", b"other")
            pack.writestr(pie + "food.json", b"{}")
            pack.writestr(pie + "model.tray", b"x" * 4096, ZIP_DEFLATED)
            pack.writestr(pie + "preview.webp", b"webp")
            pack.writestr(pie + "lettering.png", b"ink")
            pack.writestr(pie + "textures/plate.png", b"plate")
            pack.writestr(pie + "textures/detail/pie.png", b"pie")
            pack.writestr("assets/campus/food/pie_roll/model.tray", b"roll")

        with ZipFile(data) as pack:
            mesh = pack.getinfo(pie + "model.tray").compress_size
            self.assertEqual({"pie": 2 + mesh + 4 + 3 + 5 + 3, "pie_roll": 4},
                             food_cost.measure(pack, rows))
            self.assertEqual({"pie": 5}, food_cost.measure(pack, rows[:1], namespace="home"))
            with self.assertRaisesRegex(ValueError, "命名空间"):
                food_cost.measure(pack, rows[:1])

    def test_catalog_must_match_nonempty_food_directories_one_to_one(self):
        for ids, files, problem in (
                (["pie", "pie"], ["pie/food.json"], "重复.*pie"),
                (["pie"], ["pie/food.json", "extra/textures/x.png"], "extra"),
                (["pie"], ["pie/food.json", "extra/"], "extra"),
                (["pie"], ["pie/", "pie/textures/"], "pie"),
                (["pie"], [], "pie"),
                ([], [], "清单")):
            with self.subTest(ids=ids, files=files), ZipFile(BytesIO(), "w", ZIP_DEFLATED) as pack:
                pack.writestr("assets/campus/food/", b"")
                for path in files:
                    pack.writestr("assets/campus/food/" + path, b"" if path.endswith("/") else b"{}")
                with self.assertRaisesRegex(ValueError, problem):
                    food_cost.measure(pack, [{"id": key} for key in ids])

    def test_one_more_byte_in_a_texture_breaks_the_food_limit_even_in_a_small_pack(self):
        limits = {"pie": 900, "large_pie": 1600}
        for key, kib in (("pie_roll", 850), ("pie", 900), ("large_pie", 1600)):
            with self.subTest(key=key), ZipFile(BytesIO(), "w") as pack:
                root = "assets/campus/food/"
                rows = [{"id": key}, {"id": "tea"}, {"id": "soup"}]
                pack.writestr(root + "tea/food.json", b"{}")
                pack.writestr(root + "soup/food.json", b"{}")
                pack.writestr(root + key + "/model.tray", b"x" * (kib * 1024))
                # 另两道很小，整包始终在平均预算内。
                package_bytes = (kib + 1) * 1024
                self.assertIsNone(food_cost.check(food_cost.measure(pack, rows), package_bytes, special_kib=limits))
                pack.writestr(root + key + "/textures/new.png", b"x")
                with self.assertRaisesRegex(ValueError, f"{key}.*{kib} KiB.*超出 1 B"):
                    food_cost.check(food_cost.measure(pack, rows), package_bytes, special_kib=limits)

    def test_package_limit_counts_zip_overhead_and_grows_with_the_catalog(self):
        costs = {"tea": 670 * 1024, "soup": 680 * 1024}
        self.assertIsNone(food_cost.check(costs, 1360 * 1024))
        with self.assertRaisesRegex(ValueError, "整包.*680 KiB.*超出 1 B"):
            food_cost.check(costs, 1360 * 1024 + 1)
        costs["new_dish"] = 680 * 1024
        self.assertIsNone(food_cost.check(costs, 2040 * 1024))
        with self.assertRaisesRegex(ValueError, "整包.*超出 1 B"):
            food_cost.check(costs, 2040 * 1024 + 1)

    def test_reports_all_excess_bytes_and_a_remedy_in_one_error(self):
        costs = {"new_food": 850 * 1024 + 5, "pie": 900 * 1024 + 7, "large_pie": 1600 * 1024 + 11,
                 "tea": 20 * 1024, "soup": 20 * 1024}
        with self.assertRaises(ValueError) as error:
            food_cost.check(costs, 3400 * 1024 + 13, special_kib={"pie": 900, "large_pie": 1600})
        message = str(error.exception)
        for label, excess in (("new_food", 5), ("pie", 7), ("large_pie", 11), ("整包", 13)):
            self.assertRegex(message, f"{label}.*超出 {excess} B")
        self.assertNotIn("tea", message)
        self.assertRegex(message, "建议.*(网格|贴图)")
