"""python -B tools/gust/test_tumble.py，另在 Blender -b --factory-startup 下用 -P 验证网格。"""
from math import dist, radians, sin, cos
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parent / "sparrow")]

import lens
import tumble

try:
    import bpy
except ImportError:
    bpy = None


class Acting(unittest.TestCase):
    def test_feet_slide_then_one_talon_locks(self):
        idle = tumble.pose(1.5)
        self.assertLess(dist(idle.body, (-4, -9, 7.5)), .15)
        self.assertGreater(idle.beak[0], idle.body[0])
        self.assertGreater(idle.beak[1], idle.body[1])
        self.assertGreater(idle.beak[2], idle.body[2])
        self.assertTrue(all(pt[2] == 0 for pt in idle.feet))
        self.assertGreater(tumble.pose(2.4).feet[0][2], 1)
        self.assertLess(tumble.pose(2.9).feet[0][1], -16)
        arc = [tumble.pose(f/30) for f in range(99, 131)]
        for p in arc:
            self.assertEqual(p.feet[1], (0, -16, 0))
            self.assertGreater(dist(p.feet[0], p.feet[1]), 4)
            self.assertGreater(p.beak[0], p.body[0])
            self.assertLess(p.beak[2], p.body[2])
            self.assertLess(dist(p.body, (0, -22, -6)), 4)
        self.assertGreater(max(p.body[0] for p in arc) - min(p.body[0] for p in arc), 2)
        self.assertGreater(lens.project(4.8, tumble.pose(4.8).body)[1], 1.25)

    def test_beak_taps_then_looks_in_again(self):
        for hit in (52,62):
            self.assertAlmostEqual(tumble.pose(hit/30).beak[1], -1, delta=.04)
            for f in (hit-3,hit+3):
                self.assertLess(tumble.pose(f/30).beak[1], -3)
        for f in range(181,197):
            t = f/30
            p = tumble.pose(t)
            u, v = lens.project(t,p.eye)
            self.assertTrue(.03 < u < .33 and .7 < v < .99, (f,u,v))
            self.assertLess(p.body[1], -16)
            self.assertGreater(p.beak[1], p.head[1])
            self.assertGreater(lens.opening(t)[0], 70)

    def test_readable_foot_and_gaze(self):
        for f in range(100,130):
            t = f/30
            p = tumble.pose(t)
            # 距石沿留出脚掌和小腿，不让肚皮直接贴在沿上。
            top = lens.project(t,(p.body[0],p.body[1],p.body[2]+5.1))
            wrist = lens.project(t,p.feet[1])
            self.assertGreater(top[1]-wrist[1], .017, f)
            self.assertLess(p.eye[1], p.head[1]-1, f)
        self.assertLess(lens.project(6.55,tumble.pose(6.55).eye)[1], 1.)


@unittest.skipUnless(bpy, "Blender only")
class Sparrow(unittest.TestCase):
    def test_static_mesh_and_clearance(self):
        import numpy as np

        scene = bpy.context.scene
        before = set(scene.objects)
        show = tumble.build()
        bird = set(scene.objects) - before
        self.assertTrue(before.issubset(scene.objects[:]))
        self.assertTrue(all(o.type in ('MESH','EMPTY') and not o.animation_data for o in bird))
        meshes = {o:o.data for o in bird if o.type == 'MESH'}
        vertices = {}
        for o, m in meshes.items():
            self.assertFalse(m.validate())
            a = np.empty(len(m.vertices)*3, dtype=np.float32)
            m.vertices.foreach_get('co',a)
            vertices[o] = a.reshape(-1,3)

        def world(o):
            a = np.asarray(o.matrix_world)
            return vertices[o] @ a[:3,:3].T + a[:3,3]

        prev = {}
        for f in range(0,211):
            t = f/30
            show(t)
            bpy.context.view_layer.update()
            p = tumble.pose(t)
            tip = world(scene.objects['Bird.beak'])[-1]
            self.assertLess(dist(p.beak,tip),1e-4)
            for side in ('near','far'):
                shoulder = scene.objects['Bird.shoulder.'+side].matrix_world.to_quaternion()
                if side in prev:
                    self.assertGreater(abs(shoulder.dot(prev[side])),.9, ('flipped',side,f))
                prev[side] = shoulder
            xyz = np.concatenate([world(o) for o in meshes])
            x,y,z = xyz.T
            self.assertFalse(((z<-.0001) & (z>-4) & (y>-15.9999)).any(), ('stone',f))
            self.assertFalse(((z<=-4) & (y>-10)).any(), ('wall',f))
            # 连同镂空一起，把每扇窗按实心板做保守检查。
            for side, deg in zip((-1,1),lens.opening(t)):
                a = radians(side*deg)
                gap = y*cos(a) - (x-side*32)*sin(a)
                along = -side*((x-side*32)*cos(a)+y*sin(a))
                self.assertFalse(((z>.24)&(abs(gap)<1)&(along>0)&(along<32)).any(), ('leaf',f))
            if 99<=f<=130:
                for j in range(3):
                    toe = world(scene.objects[f'Bird.toe.far.{j}'])
                    self.assertTrue(((toe[:,1]>-15.8)&(abs(toe[:,2])<.001)).any())
                wrist = world(scene.objects['Bird.palm.far'])
                self.assertLess(wrist[:,1].max(), -15.999)
                self.assertLess(wrist[:,2].max(), -.1)
                self.assertLess(world(scene.objects['Bird.palm.near'])[:,1].max(), -18)
            if 144<=f<=172:
                eye,look,_,up,mm = lens.basis(t)
                d = xyz-eye
                self.assertGreater((.5-(d @ up)*mm*9/(36*16*(d @ look))).min(),1)
            if f == 45:
                still = {o:o.matrix_world.copy() for o in bird}
        show(1.5)
        bpy.context.view_layer.update()
        self.assertEqual(still, {o:o.matrix_world for o in bird})
        self.assertEqual(meshes, {o:o.data for o in bird if o.type == 'MESH'})
        self.assertEqual(set(scene.objects),before | bird)
        print("Blender:",len(meshes),"meshes,",len(xyz),"vertices")


if __name__ == "__main__":
    result = unittest.main(argv=[__file__],exit=False)
    if not result.result.wasSuccessful():
        raise AssertionError('tumble failed')
