from math import hypot
import os
from pathlib import Path
from statistics import mean
import unittest

from recipes import MENU, dish

NATIVE = Path(os.environ.get("SHIYUN_NATIVE_SHAPES", Path(__file__).resolve().parents[2]/"app/build/exports/breakfast"))


class Signature(unittest.TestCase):
    def test_custard_is_sauced_in_the_middle_with_a_bright_yellow_edge(self):
        k=dish(next(r for r in MENU if r.slug=="custard"),NATIVE)
        egg=next(p for p in k.parts if p.name=="蒸蛋")
        def region(lo,hi):
            samples=[rgb for (x,y,_),rgb in zip(egg.verts,egg.colors) if lo<=hypot(x,y)<hi]
            return tuple(map(mean,zip(*samples)))
        center=region(0,2.5)
        rim=region(6,8)
        self.assertGreater(rim[1]-center[1],60)
        # 保留明亮暖黄，同时避免边缘过饱和成柠檬色，或泛白失去蛋色。
        self.assertTrue(rim[0]>238 and rim[1]>196 and 100<rim[2]<149)
        self.assertTrue(center[0]>center[1]*1.5 and center[1]>center[2]*1.5)
        meat=next(p for p in k.parts if p.name=="肉末")
        self.assertGreater(len(meat.faces),1000)
        self.assertGreater(max(x for x,_,_ in meat.verts)-min(x for x,_,_ in meat.verts),5)
        self.assertTrue(all(r>g>b for r,g,b in meat.colors))
        # 细碎的脂絮只在少量断面露出，不能把每块都涂成红褐色的亮圆豆子。
        pale=sum(g>150 for _,g,_ in meat.colors)
        self.assertTrue(10<pale<len(meat.colors)*.09)
        self.assertGreater(meat.rough,egg.rough+.14)

    def test_two_existing_dishes_use_the_android_meshes(self):
        native = [r for r in MENU if r.author == "native_dishes"]
        self.assertCountEqual(["buns", "custard"], [r.slug for r in native])
        for recipe in native:
            with self.subTest(dish=recipe.name):
                item=dish(recipe,NATIVE)
                groups={p.name for p in item.parts}
                if recipe.slug=="buns":
                    self.assertEqual(sum(n.startswith("鲜肉包") for n in groups),3)
                    self.assertGreater(item.summary()["triangles"],30000)
                else:
                    self.assertTrue({"蒸蛋","釉碗","肉末"}.issubset(groups))
                    self.assertNotIn("葱圈",groups)
                    self.assertGreater(item.summary()["triangles"],18000)
                self.assertLess(max(item.summary()["max"]),11)
                self.assertGreater(item.summary()["max"][2]-item.summary()["min"][2],6)


if __name__=="__main__":
    unittest.main()
