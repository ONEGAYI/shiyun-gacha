"""单测用 unittest discover；验收实物用 python -B test_tray_mesh.py <输出目录>。"""
import argparse
from pathlib import Path
import struct
import sys
import unittest

import numpy as np

from kitchen import Kitchen
from recipes import MENU, dish
from tray_mesh import from_kitchen, pack, refine_tops


class TrayTest(unittest.TestCase):
    def test_local_frame_and_hard_edges(self):
        k = Kitchen()
        k.box("长碟", (4, -3, -1), (10, 10, 2), "1256ff", rough=.23)
        k.box("酥饼", (4, -6, 1), (2, 2, 2), "b57834", rough=.62)
        v, f = from_kitchen(k)
        dish = v[v[:, 11] == 0]
        pie = v[v[:, 11] == 1]
        self.assertAlmostEqual(dish[:, 1].min(), 0.)
        self.assertAlmostEqual(pie[:, 1].min(), dish[:, 1].max())
        self.assertGreater(pie[:, 2].mean(), 0.)  # 原摄影机位在 Blender 的 -Y 侧
        np.testing.assert_allclose(dish[:, [0, 2]].mean(axis=0), 0, atol=1e-6)
        np.testing.assert_allclose(dish[0, 6:9], np.array([18, 86, 255])/255)
        np.testing.assert_allclose(dish[:, 9], .23)
        np.testing.assert_allclose(pie[:, 9], .62)
        self.assertTrue((v[:, 12] < 0).all())
        a, b, c = v[f, :3].transpose(1, 0, 2)
        n = np.cross(b-a, c-a)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        for i in range(3):
            np.testing.assert_allclose(v[f[:, i], 3:6], n, atol=1e-6)

    def test_fruit_can_lag_but_yogurt_and_cup_do_not(self):
        k = Kitchen()
        k.lathe("青釉 · 杯", [(0, -7), (3, -7), (4, 0), (0, 0)], "a4d9d9")
        k.torus("杯弦纹", (0, 0, -.1), 4, .03, "d3ab13")
        k.ell("酸奶", (0, 0, 0), (3, 3, .1), "ffffff")
        k.ell("蓝莓", (0, 0, 1), (1, 1, 1), "444080")
        v, f = from_kitchen(k)
        width, height, depth = np.ptp(v[:, :3], axis=0)
        self.assertAlmostEqual(max(width, depth), 1., places=6)
        self.assertLessEqual(height, .650001)
        self.assertGreater(height, .64)
        self.assertTrue(((v[:, 11] == 1) == (v[:, 6] < .4)).all())
        self.assertTrue(np.all(np.ptp(v[f, 11], axis=1) == 0))
        fruit = v[v[:, 11] == 1]
        self.assertTrue((fruit[:, 4] > .95).any())
        self.assertTrue((fruit[:, 4] < -.95).any())
        self.assertLess(len(v), f.size)

    def test_liquids_decorations_and_three_buns(self):
        rigid = ("青釉 · 豆浆杯", "青釉 · 把手", "青弦纹 · 竹影", "靛青线", "描金口",
                 "豆浆", "浮沫", "豆香泡沫", "釉碗", "蒸蛋", "米糜", "胡椒汤", "浅金汤",
                 "红油花", "香油花", "芝麻酱底", "蒸笼纸", "咖啡 · 奶泡", "豉油 · 汁底",
                 "汤底 · 酸菜鱼", "酱汁底 · 糖醋汁", "可乐 · 玻璃杯", "可乐 · 焦糖液", "可乐 · 气泡")
        moving = ("鲜肉包1", "鲜肉包2", "鲜肉包3", "肉末", "芝麻酱碱面", "油条左股", "紫菜", "鱼片",
                  "冰块")
        k = Kitchen()
        for i, name in enumerate(rigid + moving):
            k.ell(name, (0, 0, i), (5, 5, .2), "ffffff" if name in rigid else "dd7700")
        v, _ = from_kitchen(k)
        self.assertTrue(((v[:, 11] == 0) == (v[:, 8] == 1)).all())

    def test_dough_light_uses_named_parts_not_tint_or_roughness(self):
        k = Kitchen()
        names = ("鲜肉包1", "鲜肉包2", "鲜肉包3", "鲜肉小馄饨", "荷叶薄皮",
                 "青釉 · 碟", "油润糯米馅", "蛋皮丝", "奶黄包", "鲜肉包酱汁")
        weights = (.8, .8, .8, 1., 1., -1., -1., -1., -1., -1.)
        for i, name in enumerate(names):
            k.box(name, (0, 0, 2*i), (4, 4, 1), "47311f", rough=.12)
        v, f = from_kitchen(k)
        self.assertTrue((v[:, 12] == -1.).all())
        np.testing.assert_array_equal(v[:, 13], np.repeat(weights, 36))
        self.assertTrue((np.ptp(v[f, 13], axis=1) == 0.).all())

    def test_binary_layout(self):
        v = np.arange(42, dtype=">f8").reshape((3, 14))
        f = np.array([[2, 0, 1]], dtype=">i8")
        blob = pack(v, f, b"texture")
        self.assertEqual(blob, struct.pack("<4siii42f3I", b"TR01", 3, 3, 7,
                                           *range(42), 2, 0, 1) + b"texture")

    def test_cruller_fold_on_flat_plate_has_a_normal_and_two_feet(self):
        k = dish(next(r for r in MENU if r.slug == "soy_cruller"))
        v, f = from_kitchen(k)
        self.assertEqual(len(f), k.summary()["triangles"])
        np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1., atol=1e-6)
        # 左后豆浆碗、右前长碟同落在桌面；不能有浮起的第二器皿。
        foot = v[v[:, 1] < 1e-6, :3]
        self.assertTrue(((foot[:, 0] < -.15) & (foot[:, 2] < -.15)).any())
        self.assertTrue(((foot[:, 0] > .15) & (foot[:, 2] > .15)).any())

    def test_foam_on_a_large_fan_does_not_cast_a_ray_to_the_center(self):
        k = dish(next(r for r in MENU if r.slug == "soy_cruller"))
        milk = next(p for p in k.parts if p.name == "豆浆")
        k.parts = [milk]
        v, f = from_kitchen(k)
        dense, faces = refine_tops(v, f)
        # 粗三角扇会让泡沫阴影一路插值到碗心。仅上表面要有足够采样密度。
        i, j = faces.ravel(), np.roll(faces, 1, axis=1).ravel()
        up = (dense[i, 4] > .9) & (dense[j, 4] > .9)
        self.assertLess(np.linalg.norm(dense[i[up], :3] - dense[j[up], :3], axis=1).max(), .05)
        edges, uses = np.unique(np.sort(np.column_stack([i, j]), axis=1), axis=0, return_counts=True)
        self.assertTrue((uses == 2).all())  # 共边两侧一起剖分，不留裂缝
        np.testing.assert_array_equal(dense[:len(v)], v)


class Assets(unittest.TestCase):
    """从手机一侧的字节布局独立检查，不调用生成器的读取逻辑。"""

    def check_folder(self, folder, targets):
        expected = {r.slug for r in MENU} | {"tea_egg", "soy_milk"}
        self.assertEqual(len(expected), len(MENU) + 2)
        found = {p.stem for p in folder.glob("*.tray")}
        if targets:
            self.assertTrue(set(targets) <= expected & found)
        else:
            self.assertEqual(found, expected)
        for slug in targets or sorted(expected):
            data = (folder / (slug + ".tray")).read_bytes()
            magic, count, size, png = struct.unpack_from("<4siii", data)
            print(slug, count, "vertices", size//3, "triangles", png, "PNG bytes")
            self.assertEqual(magic, b"TR01")
            self.assertTrue(0 < count < 65536 and 0 < size <= 75000*3 and size % 3 == 0)
            self.assertEqual(len(data), 16 + count*56 + size*4 + png)
            v = np.frombuffer(data, "<f4", count*14, 16).reshape(-1, 14)
            f = np.frombuffer(data, "<u4", size, 16 + count*56).reshape(-1, 3)
            self.assertEqual(f.max(), count-1)
            self.assertEqual(len(np.unique(f)), count)
            self.assertTrue(np.isfinite(v).all())
            self.assertTrue(((v[:, 6:12] >= 0) & (v[:, 6:12] <= 1)).all())
            self.assertLess(v[:, 10].min(), .85)
            self.assertGreater(v[:, 10].max(), .97)
            self.assertGreaterEqual(v[:, 10].min(), .31)
            self.assertEqual(set(v[:, 11]), {0} if slug in ("soy_milk", "coffee") else {0, 1})
            self.assertTrue((np.ptp(v[f, 11], axis=1) == 0).all())
            self.assertAlmostEqual(v[:, 1].min(), 0., places=6)
            self.assertTrue(.1 < v[:, 1].max() <= .650001)
            self.assertAlmostEqual(np.ptp(v[:, [0, 2]], axis=0).max(), 1., places=5)
            self.assertTrue((v[v[:, 1] < 1e-5, 11] == 0).all())
            np.testing.assert_allclose(np.linalg.norm(v[:, 3:6], axis=1), 1., atol=1e-5)
            a, b, c = v[f, :3].astype(float).transpose(1, 0, 2)
            area = np.cross(b-a, c-a)
            self.assertTrue((np.linalg.norm(area, axis=1) > 0).all())
            self.assertGreater((area * a).sum(), 0)
            if slug == "tea_egg":
                image = data[-png:]
                self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
                self.assertEqual(image[-8:], b"IEND\xaeB`\x82")
                w, h = struct.unpack_from(">II", image, 16)
                self.assertTrue(w >= 1024 and h >= 1152 + 512)
                self.assertTrue(((v[:, 12:] >= 0) & (v[:, 12:] <= 1)).all())
                self.assertLess(v[v[:, 11] == 0, 13].max(), v[v[:, 11] == 1, 13].min())
            else:
                self.assertEqual(png, 0)
                self.assertTrue((v[:, 12] < 0).all())
            # 真实 UV 的纵坐标不是柔光；旧素材和其余菜仍为关闭状态。
            soft = np.where(v[:, 12] < 0, v[:, 13], -1.)
            self.assertTrue((np.ptp(soft[f], axis=1) == 0).all())
            self.assertTrue((soft[v[:, 11] == 0] == -1.).all())
            if slug == "buns":
                self.assertTrue((soft[v[:, 11] == 1] == np.float32(.8)).all())
            elif slug in ("shaomai", "wontons"):
                skin = "荷叶薄皮" if slug == "shaomai" else "鲜肉小馄饨"
                k = dish(next(r for r in MENU if r.slug == slug))
                named = sum(len(p.verts) for p in k.parts if p.name == skin)
                self.assertGreater(named, 0)
                self.assertEqual(set(soft), {-1., 1.})
                self.assertEqual(np.count_nonzero(soft == 1.), named)
            else:
                self.assertTrue((soft == -1.).all())
            print(slug, np.count_nonzero(soft > 0), "soft vertices")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        unittest.main()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("folder", type=Path)
        parser.add_argument("--only", nargs="+")
        args = parser.parse_args()
        Assets().check_folder(args.folder, args.only)
