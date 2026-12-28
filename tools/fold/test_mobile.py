"""手机晚餐：普通 Python 验摄影；用 Blender 执行本文件还检查空景。"""
from math import cos, dist, radians, sin
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import mobile, score


def tray_point(row, xyz):
    """按手机 TrayGLCamera 的眼矩阵与全幅投影回放一粒顶点。"""
    x, y, width, pitch, yaw, roll, tip, depth, _, _ = row
    point = list(xyz)
    for axis, angle in [(1, yaw), (0, tip), (2, roll), (0, pitch)]:
        i, j = (axis+1) % 3, (axis+2) % 3
        c, s = cos(radians(angle)), sin(radians(angle))
        point[i], point[j] = c*point[i]-s*point[j], s*point[i]+c*point[j]
    a, b, z = point
    return (180 + (x-180+width*a)*depth/(depth-z),
            320 + (y-320-width*b)*depth/(depth-z))


class RailTest(unittest.TestCase):
    def test_rail_follows_the_baked_foot_and_rim(self):
        rows = list(struct.iter_unpack('<10f', mobile.rail()))
        self.assertEqual(len(rows), 300)
        for f, row in enumerate(rows):
            self.assertEqual(row[9], float(f >= 182))
            if f < 182:
                continue
            ref, dish = score.camera(f), score.meal(f)
            self.assertAlmostEqual(row[2]*row[7], ref.mm*10, places=3)
            self.assertAlmostEqual(row[1]+row[8], 640*ref.project(
                (*dish.xyz[:2], score.bed(f)+.24))[1], places=3)
            # 原碗口径 18.66 cm，braise 用 Blender XYZ 欧拉角围绕整碗支点转动。
            for a, b, c in [(0,0,0), (9.33,0,4.85), (0,-9.33,4.85), (-4,3,7.7)]:
                actual = tray_point(row, (a/18.66, c/18.66, -b/18.66))
                for angle in (dish.tilt*.5, dish.tilt, dish.turn):
                    b, c = b*cos(angle)-c*sin(angle), c*cos(angle)+b*sin(angle)
                    a, b, c = b, c, a
                u, v = ref.project(tuple(p+d for p, d in zip(dish.xyz, (a,b,c))))
                self.assertLess(dist(actual, (360*u, 640*v)), .001, f)
        self.assertGreater(rows[221][8], 60)
        self.assertEqual(rows[239][8], 0)
        self.assertGreater(rows[242][8], 3)
        self.assertEqual(rows[249][8], 0)

    @unittest.skipIf('bpy' in sys.modules, '遮挡表用带 Pillow 的工程 Python 生成')
    def test_cover_opens_between_the_lids_then_clears_the_near_triangle(self):
        work = Path(__file__).resolve().parents[2] / 'build'
        work.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=work) as tmp:
            mobile.main([tmp, '--rail-only'])
            self.assertEqual({p.name for p in Path(tmp).iterdir()}, {'rail.bin', 'cover.bin'})
            self.assertEqual((Path(tmp)/'rail.bin').stat().st_size, 12000)
            data = (Path(tmp)/'cover.bin').read_bytes()
        frame = 360*640
        self.assertEqual(len(data), 21*frame)

        def sample(f, x, y):
            return data[(f-182)*frame + y*360+x]

        self.assertEqual(max(data[:frame]), 0)
        # 对照手机空景 F185、189、194：同一高度的纸、缝、纸；近尖最后让出盘沿。
        self.assertEqual([sample(185,x,320) for x in (140, 171, 210)], [0,255,0])
        self.assertEqual([sample(f,154,350) for f in (189,194)], [0,255])
        self.assertEqual([sample(f,225,305) for f in (189,194)], [0,255])
        self.assertEqual(sample(189,180,322), 255)
        self.assertEqual(min(data[-frame:]), 255)


@unittest.skipUnless('bpy' in sys.modules, '需在 Blender 内检查布景')
class StageTest(unittest.TestCase):
    def test_original_night_without_food(self):
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Euler, Vector

        scene = mobile.empty_stage()
        self.assertEqual((scene.render.resolution_x, scene.render.resolution_y), (540, 960))
        self.assertEqual((scene.frame_start, scene.frame_end, scene.render.fps), (1, 300, 30))
        self.assertEqual(scene.render.image_settings.file_format, 'JPEG')
        self.assertTrue(scene.render.use_compositing)
        self.assertIn('匣底', scene.objects)
        self.assertIn('月痕', scene.objects)
        self.assertNotIn('食器', scene.objects)
        self.assertNotIn('双弦饭碗', scene.objects)

        # Blender 的真实取景框还受传感器方向、画幅和时间轴起点影响。
        rows = list(struct.iter_unpack('<10f', mobile.rail()))
        for f in (185, 189, 194, 203, 215, 221, 230, 239, 242, 299):
            scene.frame_set(f+1)
            dish = score.meal(f)
            pose = Euler((dish.tilt*.5, dish.tilt, dish.turn), 'XYZ')
            rim = Vector(dish.xyz) + pose.to_matrix() @ Vector((9.33, 0, 4.85))
            u, v, _ = world_to_camera_view(scene, scene.camera, rim)
            actual = tray_point(rows[f], (.5, 4.85/18.66, 0))
            self.assertLess(dist(actual, (360*u, 640*(1-v))), .001, f)
        self.assertAlmostEqual(scene.camera.data.dof.aperture_fstop, .18, places=4)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError('晚餐空景或摄影表不符')
