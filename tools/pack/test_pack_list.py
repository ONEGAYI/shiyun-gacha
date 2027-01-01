"""目录声明决定包名与顺序，不能让未经校验的键进入文件路径。"""
import unittest

import pack_list


class PackListTest(unittest.TestCase):
    def test_catalog_declares_order_without_a_fixed_roster_or_foods(self):
        catalog = {"packs": ["tea-2", "a_b", "x" * 60]}
        self.assertEqual(("tea-2", "a_b", "x" * 60), pack_list.pack_keys(catalog))
        self.assertEqual(("solo",), pack_list.pack_keys({"packs": ["solo"]}))

    def test_rejects_missing_empty_duplicate_or_unsafe_keys(self):
        for catalog in (None, [], {}, {"packs": None}, {"packs": "tea"}, {"packs": []},
                        {"packs": {"tea": {}}}, {"packs": ["tea", "tea"]}):
            with self.subTest(catalog=catalog), self.assertRaisesRegex(ValueError, "packs"):
                pack_list.pack_keys(catalog)
        for key in ("", None, 1, [], {}, ".", "..", "../tea", r"a\b", "a:b", "tea.sypack", "Hot",
                    "茶", "tea\n", "x" * 61, "con", "aux", "nul", "prn", "com1", "lpt9"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "packs"):
                pack_list.pack_keys({"packs": ["tea", key]})

    def test_lock_requires_exact_key_set_but_follows_catalog_order(self):
        lock = {"format": 1, "catalog": {"packs": ["tea", "cake"]}, "packs": {"cake": {}, "tea": {}}}
        self.assertEqual(("tea", "cake"), pack_list.locked_pack_keys(lock))
        for version in (None, "1", True, 1.0, 2):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "格式"):
                pack_list.locked_pack_keys(dict(lock, format=version))
        for packs in (None, ["tea", "cake"], {"tea": {}}, {"tea": {}, "cake": {}, "pie": {}},
                      {"tea": {}, "pie": {}}):
            with self.subTest(packs=packs), self.assertRaisesRegex(ValueError, "packs"):
                pack_list.locked_pack_keys(dict(lock, packs=packs))
        for invalid in (None, {}, {"format": 1}, dict(lock, catalog={"packs": ["tea", "tea", "cake"]}),
                        dict(lock, catalog={"packs": ["aux"]}, packs={"aux": {}})):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                pack_list.locked_pack_keys(invalid)
