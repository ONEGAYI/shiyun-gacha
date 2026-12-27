import unittest
from recipes import MENU, dish


class Recipes(unittest.TestCase):
    def test_new_breakfasts_are_real_meshes(self):
        self.assertEqual(18,len(MENU))
        self.assertEqual(18,len({r.slug for r in MENU}))
        self.assertEqual(18,len({r.name for r in MENU}))
        for r in MENU[:16]:
            with self.subTest(name=r.name):
                k=dish(r)
                report=k.validate()
                self.assertGreater(report["triangles"],5000)
                # 汤粥的原点在汤面，碟装食物的原点是碟底，不能比较绝对高度。
                self.assertGreater(report["max"][2]-report["min"][2],2.5)
                self.assertGreater(report["max"][2],.72 if r.section=="热汤粥面" else 1.4)
                self.assertLess(report["min"][2],0.)
                self.assertLess(max(report["max"]),21)
                print(r.slug,report["vertices"],report["triangles"],report["parts"])


if __name__=="__main__":
    unittest.main()
