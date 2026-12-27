"""blender -b --factory-startup -t 2 --python-exit-code 1 -P tools/gust/test_garden.py"""
from math import radians
from pathlib import Path
import sys
import unittest

import bpy
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lens


def bounds(obj):
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return tuple(round(x, 3) for axis in zip(*points) for x in (min(axis), max(axis)))


def collider(objects):
    """计入磨边后的实物轮廓；不能拿包围盒代替花窗。"""
    deps = bpy.context.evaluated_depsgraph_get()
    verts, faces = [], []
    for obj in objects:
        mesh = obj.evaluated_get(deps).data
        base = len(verts)
        verts.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        faces.extend([base + i for i in p.vertices] for p in mesh.polygons)
    return BVHTree.FromPolygons(verts, faces)


class Garden(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import garden
        cls.before = set(bpy.context.scene.objects)
        cls.pose = staticmethod(garden.build())
        cls.parts = set(bpy.context.scene.objects) - cls.before
        cls.left = bpy.data.objects['Garden.Left']
        cls.right = bpy.data.objects['Garden.Right']

    def at(self, t):
        self.pose(t)
        bpy.context.view_layer.update()

    def test_sill_and_grip(self):
        self.at(0)
        self.assertTrue(self.before.issubset(bpy.context.scene.objects))
        self.assertTrue(all(o.type == 'MESH' for o in self.parts))
        self.assertLessEqual(max(bounds(o)[3] for o in self.parts), 4)
        self.assertEqual(bounds(bpy.data.objects['Garden.Sill'])[2:], (-16, 4, -4, 0))
        fixed = collider(self.parts - {self.left, self.right})
        for x in (-3, 0, 3):
            for z, y in ((-.16, -16), (-2, -16), (-3.84, -16), (-5, -10), (-34, -10)):
                hit = fixed.ray_cast((x, -30, z), (0, 1, 0))[0]
                self.assertAlmostEqual(hit.y, y, places=4)
            hit = fixed.ray_cast((x, -15.84, 1), (0, 0, -1))[0]
            self.assertAlmostEqual(hit.z, 0, places=4)

    def test_open_quatrefoils_in_closeup(self):
        self.at(1.5)
        solid = collider(self.parts)
        for x in (-16, 16):
            # 四瓣内径大，斜向收肩，正中不能有玻璃或背板。
            for dx, dz in ((0, 0), (-5, 0), (5, 0), (0, 6), (0, -6)):
                self.assertIsNone(solid.ray_cast((x + dx, -2, 22 + dz), (0, 1, 0))[0])
            for dx in (-3.45, 3.45):
                for dz in (-3.86, 3.86):
                    self.assertIsNotNone(solid.ray_cast((x + dx, -2, 22 + dz), (0, 1, 0))[0])
        left, right = [solid.ray_cast((-16, 0, 22), (sign, 0, 0))[0] for sign in (-1, 1)]
        a, b = lens.project(1.5, left)[0], lens.project(1.5, right)[0]
        self.assertTrue(0 < a < b < 1)
        self.assertTrue(.2 < b - a < .36, (a, b))

    def test_sweeps_and_rebounds_clear_of_wall_stone_dew_and_each_other(self):
        self.at(0)
        self.assertEqual(tuple(self.left.location), (-32, 0, 0))
        self.assertEqual(tuple(self.right.location), (32, 0, 0))
        for sash in (self.left, self.right):
            self.assertEqual(bounds(sash)[2:5], (-1, 1, .24))
        fixed = collider(self.parts - {self.left, self.right})
        for frame in (*range(149, 213), 299, 0):
            t = frame / lens.FPS
            self.at(t)
            left, right = lens.opening(t)
            self.assertAlmostEqual(self.left.rotation_euler.z, -radians(left), places=6)
            self.assertAlmostEqual(self.right.rotation_euler.z, radians(right), places=6)
            a, b = collider([self.left]), collider([self.right])
            self.assertFalse(a.overlap(b), frame)
            self.assertFalse(fixed.overlap(a) or fixed.overlap(b), frame)
        self.assertTrue(all(o.animation_data is None for o in self.parts))


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Garden)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise AssertionError('花窗灰模契约未通过')
