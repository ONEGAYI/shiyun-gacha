"""在仓库根运行 blender -b -t 2 --factory-startup --python-exit-code 1 -P tools/sparrow/test_joinery.py。"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import bpy
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))


def part(name):
    return bpy.data.objects['Join.' + name]


def bounds(name):
    obj = part(name)
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return tuple(round(a, 3) for axis in zip(*points) for a in (min(axis), max(axis)))


def collider(objects):
    """用倒角后的世界网格检测碰撞，不能拿包围盒代替有开口的扣。"""
    deps = bpy.context.evaluated_depsgraph_get()
    vertices, faces = [], []
    for obj in objects:
        mesh = obj.evaluated_get(deps).data
        base = len(vertices)
        vertices.extend(obj.matrix_world @ v.co for v in mesh.vertices)
        faces.extend([base + i for i in f.vertices] for f in mesh.polygons)
    return BVHTree.FromPolygons(vertices, faces)


class Joinery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import joinery
        cls.pose = staticmethod(joinery.build())

    def at(self, angle=0, opening=0):
        self.pose(SimpleNamespace(angle=angle, opening=opening))
        bpy.context.view_layer.update()

    def test_perch_and_knob_follow_both_pivots(self):
        self.at()
        self.assertEqual(bounds('Rod'), (-16, 6, -10.35, -8.65, 32.15, 33.85))
        self.assertEqual(bounds('Knob'), (4.4, 7.6, -11.1, -7.9, 31.4, 34.6))
        self.assertEqual(bounds('Tongue'), (-27, -16, -10.25, -8.75, 32.25, 33.75))
        self.at(60)
        self.assertAlmostEqual(part('Knob').matrix_world.translation.z, 13.94744, places=4)
        self.at(60, 90)
        x, y, z = part('Knob').matrix_world.translation
        self.assertAlmostEqual(x, 51.5, places=4)
        self.assertAlmostEqual(y, -47, places=4)
        self.assertAlmostEqual(z, 13.94744, places=4)
        self.at()
        self.assertEqual(bounds('Knob'), (4.4, 7.6, -11.1, -7.9, 31.4, 34.6))

    def test_keeper_catches_then_releases(self):
        self.at()
        keeper = collider([part('Keeper')])
        # 沿短舌的槽向前、后、下方都碰到扣，上方畅通。
        for direction in [(0, -1, 0), (0, 1, 0), (0, 0, -1)]:
            hit = keeper.ray_cast((-25, -9.5, 33), direction)[3]
            self.assertIsNotNone(hit)
            self.assertTrue(.75 < hit < 1.1, hit)
        self.assertIsNone(keeper.ray_cast((-25, -9.5, 33), (0, 0, 1))[0])
        for angle in range(61):
            self.at(angle)
            self.assertFalse(keeper.overlap(collider([part('Tongue')])), angle)
        for angle in (0, 24, 27, 36, 59.5):
            # 推开约 1.4 cm 应被前叉截住，除非短舌已越扣。
            self.at(angle, 1.2)
            self.assertEqual(bool(keeper.overlap(collider([part('Tongue')]))), angle < 27, angle)

    def test_sash_sweeps_out_without_hitting_the_frame(self):
        self.at()
        self.assertEqual(bounds('Sill')[2:4], (-10, 10))
        self.assertEqual(bounds('Sill')[5], 0)
        self.assertEqual(bounds('LeftPost')[1], -22)
        self.assertEqual(bounds('RightPost')[0], 42)
        self.assertEqual(bounds('Head')[4], 84)
        parts = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith('Join.')]
        fixed = collider(o for o in parts if not o.parent)
        for opening in [0, .5, 1, 1.5, 2, 2.5, 3, *range(4, 82, 2), 81]:
            self.at(36 if opening < 4 else 59.5, opening)
            moving = collider(o for o in parts if o.parent)
            self.assertFalse(fixed.overlap(moving), opening)
        self.assertLess(bounds('LeftStile')[3], -57)
        self.assertAlmostEqual(sum(bounds('Keeper')[:2]) / 2, -25)

    def test_single_pane_hides_breakfast_but_shows_the_curtain(self):
        self.at()
        pane = part('Fog')
        self.assertEqual(bounds('Fog')[2:4], (0, 0))
        self.assertEqual(len(pane.data.polygons), 1)
        output = next(n for n in pane.active_material.node_tree.nodes if n.type == 'OUTPUT_MATERIAL')
        mix = output.inputs['Surface'].links[0].from_node
        self.assertEqual(mix.type, 'MIX_SHADER')
        self.assertEqual(mix.inputs[1].links[0].from_node.type, 'BSDF_DIFFUSE')
        self.assertEqual(mix.inputs[2].links[0].from_node.type, 'BSDF_TRANSPARENT')
        self.assertTrue(mix.inputs[0].is_linked, "全窗直通会提前揭晓早餐")
        ramp = mix.inputs[0].links[0].from_node
        self.assertEqual(ramp.type, 'MAP_RANGE')
        self.assertEqual(ramp.interpolation_type, 'SMOOTHSTEP')
        height = ramp.inputs['Value'].links[0].from_socket
        self.assertEqual(height.name, 'Z')
        self.assertEqual(height.node.inputs[0].links[0].from_socket.name, 'Object')
        # F0、三啄末、扣镜和滑落起点：用餐盘远沿和最高包顶的组合包住投影。
        for eye_y, eye_z in ((-71, 48), (-38, 42), (-31, 45), (-55, 41)):
            top = eye_z + (7.02 - eye_z) * (-eye_y) / (53 - eye_y)
            self.assertGreaterEqual(ramp.inputs['From Min'].default_value, top)
        self.assertEqual(ramp.inputs['To Min'].default_value, 0)
        self.assertLessEqual(ramp.inputs['From Max'].default_value, 43)
        self.assertAlmostEqual(ramp.inputs['To Max'].default_value, .30, places=2)
        self.at(59.5, 77)
        self.assertLess(bounds('Fog')[3], -3)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Joinery)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise AssertionError("窗闩几何未通过")
