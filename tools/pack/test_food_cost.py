"""只用内存 ZIP 验证食运家常的成品预算，不依赖烘焙原件。"""
from io import BytesIO
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

import food_cost


class FoodCostTest(unittest.TestCase):
    def test_triangle_limits_apply_even_to_highly_compressible_meshes(self):
        food_cost.check_faces({"new_food": 50000, "braise": 72000})
        with self.assertRaisesRegex(ValueError, "new_food.*50001"):
            food_cost.check_faces({"new_food": 50001, "egg": 21888})
        with self.assertRaisesRegex(ValueError, "braise.*72001"):
            food_cost.check_faces({"braise": 72001})

    def test_counts_compressed_files_at_any_depth_by_exact_food_id(self):
        rows = [{"model": "tea_egg", "id": "egg"}, {"id": "egg_roll"}]
        egg = "assets/shiyun/food/egg/"
        data = BytesIO()
        with ZipFile(data, "w") as pack:
            pack.writestr("manifest.json", b"{}")
            pack.writestr("assets/shiyun/tag/egg.json", b"tag")
            pack.writestr("assets/home/food/egg/model.tray", b"other")
            pack.writestr(egg + "food.json", b"{}")
            pack.writestr(egg + "model.tray", b"x" * 4096, ZIP_DEFLATED)
            pack.writestr(egg + "preview.webp", b"webp")
            pack.writestr(egg + "lettering.png", b"ink")
            pack.writestr(egg + "textures/plate.png", b"plate")
            pack.writestr(egg + "textures/detail/egg.png", b"egg")
            pack.writestr("assets/shiyun/food/egg_roll/model.tray", b"roll")

        with ZipFile(data) as pack:
            mesh = pack.getinfo(egg + "model.tray").compress_size
            self.assertEqual({"egg": 2 + mesh + 4 + 3 + 5 + 3, "egg_roll": 4},
                             food_cost.measure(pack, rows))

    def test_catalog_must_match_nonempty_food_directories_one_to_one(self):
        for ids, files, problem in (
                (["egg", "egg"], ["egg/food.json"], "重复.*egg"),
                (["egg"], ["egg/food.json", "extra/textures/x.png"], "extra"),
                (["egg"], ["egg/food.json", "extra/"], "extra"),
                (["egg"], ["egg/", "egg/textures/"], "egg"),
                (["egg"], [], "egg"),
                ([], [], "清单")):
            with self.subTest(ids=ids, files=files), ZipFile(BytesIO(), "w", ZIP_DEFLATED) as pack:
                pack.writestr("assets/shiyun/food/", b"")
                for path in files:
                    pack.writestr("assets/shiyun/food/" + path, b"" if path.endswith("/") else b"{}")
                with self.assertRaisesRegex(ValueError, problem):
                    food_cost.measure(pack, [{"id": key} for key in ids])

    def test_one_more_byte_in_a_texture_breaks_the_food_limit_even_in_a_small_pack(self):
        for key, kib in (("egg_roll", 850), ("egg", 900), ("braise", 1600)):
            with self.subTest(key=key), ZipFile(BytesIO(), "w") as pack:
                root = "assets/shiyun/food/"
                rows = [{"id": key}, {"id": "tea"}, {"id": "soup"}]
                pack.writestr(root + "tea/food.json", b"{}")
                pack.writestr(root + "soup/food.json", b"{}")
                pack.writestr(root + key + "/model.tray", b"x" * (kib * 1024))
                # 另两道很小，整包始终在平均预算内。
                package_bytes = (kib + 1) * 1024
                self.assertIsNone(food_cost.check(food_cost.measure(pack, rows), package_bytes))
                pack.writestr(root + key + "/textures/new.png", b"x")
                with self.assertRaisesRegex(ValueError, f"{key}.*{kib} KiB.*超出 1 B"):
                    food_cost.check(food_cost.measure(pack, rows), package_bytes)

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
        costs = {"bao": 850 * 1024 + 5, "egg": 900 * 1024 + 7, "braise": 1600 * 1024 + 11,
                 "tea": 20 * 1024, "soup": 20 * 1024}
        with self.assertRaises(ValueError) as error:
            food_cost.check(costs, 3400 * 1024 + 13)
        message = str(error.exception)
        for label, excess in (("bao", 5), ("egg", 7), ("braise", 11), ("整包", 13)):
            self.assertRegex(message, f"{label}.*超出 {excess} B")
        self.assertNotIn("tea", message)
        self.assertRegex(message, "建议.*(网格|贴图)")
