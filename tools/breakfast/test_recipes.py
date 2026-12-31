import json
from pathlib import Path
import unittest
from recipes import MENU, dish


class Recipes(unittest.TestCase):
    def test_phone_recipes_match_the_catalog(self):
        self.assertEqual(len(MENU), len({r.slug for r in MENU}))
        self.assertEqual(len(MENU), len({r.name for r in MENU}))
        path = Path(__file__).resolve().parents[2] / "art/pack/catalog.json"
        rows = json.loads(path.read_text(encoding="utf-8"))["foods"]
        separate = {"tea_egg", "soy_milk", "braise"}
        self.assertCountEqual([(r.slug, r.name) for r in MENU],
                              [(row["model"], row["name"]) for row in rows if row["model"] not in separate])

    def test_new_breakfasts_are_real_meshes(self):
        for r in MENU:
            if r.author == "native_dishes":
                continue  # 在 Gradle 导出真实部件后由 test_signatures 验证
            with self.subTest(name=r.name):
                k=dish(r)
                report=k.validate()
                self.assertGreater(report["triangles"],5000)
                # 汤粥的原点在汤面，碟装食物的原点是碟底，不能比较绝对高度。
                self.assertGreater(report["max"][2]-report["min"][2],2.5)
                self.assertGreater(report["max"][2],.72 if r.author in ("noodler", "potage") else 1.4)
                self.assertLess(report["min"][2],0.)
                self.assertLess(max(report["max"]),21)
                print(r.slug,report["vertices"],report["triangles"],report["parts"])


if __name__=="__main__":
    unittest.main()
