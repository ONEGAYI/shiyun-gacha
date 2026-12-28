"""Blender -b --factory-startup --python-exit-code 1 -P tools/fold/test_night.py"""
from math import dist
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import bpy
import numpy as np
from tools.fold import score, studio


class NightTest(unittest.TestCase):
    def test_art_layers_share_the_original_camera_and_clock(self):
        scene = studio.scene(360, 2)
        sampled = []
        studio.bake(scene, actors=[sampled.append])
        self.assertEqual(sampled, list(range(300)))
        for f in (0, 45, 139, 155, 164, 171, 194, 203, 221, 239, 299):
            scene.frame_set(f+1)
            ref = score.camera(f)
            self.assertLess(dist(scene.camera.location, ref.eye), .0001)
            self.assertAlmostEqual(scene.camera.data.lens, ref.mm, places=4)
            self.assertAlmostEqual(scene.camera.data.dof.focus_distance, ref.focus, places=4)

    def test_serve_racks_focus_without_scaling_or_moving_the_camera(self):
        from tools.fold import parlour
        s = studio.scene(360, 2)
        studio.bake(s, actors=[], optics=parlour.close_focus)
        for f, offset, aperture in [(155,0,.065), (221,0,.13), (299,-1,.18)]:
            s.frame_set(f+1)
            ref = score.camera(f)
            self.assertLess(dist(s.camera.location, ref.eye), .0001)
            self.assertAlmostEqual(s.camera.data.lens, ref.mm, places=4)
            self.assertAlmostEqual(s.camera.data.dof.aperture_fstop, aperture, places=4)
            self.assertAlmostEqual(s.camera.data.dof.focus_distance, ref.focus+offset, places=4)

    def test_window_is_behind_the_action_and_light_tracks_the_handoff(self):
        from tools.fold import parlour
        scene = studio.scene(360, 2)
        parlour.light(scene)
        studio.bake(scene, actors=[parlour.bind()])
        self.assertTrue(scene.render.use_compositing)
        pipeline = scene.compositing_node_group
        self.assertIsNotNone(pipeline)
        glows = [n for n in pipeline.nodes if n.bl_idname == 'CompositorNodeGlare']
        self.assertEqual(len(glows), 1)
        self.assertEqual(glows[0].inputs['Type'].default_value, 'Fog Glow')
        self.assertTrue(.01 < glows[0].inputs['Strength'].default_value < .45)
        self.assertTrue(glows[0].inputs['Image'].is_linked)
        lamps = [o for o in scene.objects if '笼灯' in o.name]
        self.assertEqual(len(lamps), 4)
        self.assertTrue(all(o.location.y > 28 for o in lamps))
        sky = bpy.data.materials['余晖'].diffuse_color
        self.assertLess(sky[1], sky[2])
        self.assertLess(max(sky[:3]), .14)
        shade = bpy.data.materials['桌心'].node_tree.nodes['匣影中心'].inputs[1]
        for f in (110,155,188,203,239):
            scene.frame_set(f+1)
            pos = shade.default_value
            if f < 203:
                self.assertGreater(dist(pos,(0,0,0)),3)
            else:
                self.assertLess(dist(pos,(0,0,0)),.12)
        scene.frame_set(140)
        self.assertGreater(scene.objects['印心'].data.energy, 50)
        scene.frame_set(222)
        self.assertLess(scene.objects['印心'].data.energy, .01)
        self.assertGreater(scene.objects['家灯'].data.energy, 9000)

    def test_brittle_crack_and_audible_contacts(self):
        from tools.fold import acoustics, foley28
        pcm = acoustics.track()
        old = foley28.track()
        self.assertEqual(pcm.shape, (480000, 2))
        self.assertEqual(pcm.dtype, np.int16)
        self.assertLess(np.max(np.abs(pcm.astype(float))), 28500)
        self.assertLess(np.abs(pcm[[0,-1]]).max(), 2)
        crack = slice(164*1600, 174*1600)
        self.assertGreater(float(np.std(pcm[crack])), 1.35*float(np.std(old[crack])))
        # 蜡裂清楚，碎片回嵌只能是一个比落瓷更小的收束点。
        def peak(f):
            return int(np.abs(pcm[f*1600:(f+1)*1600]).max())
        self.assertGreater(peak(168), max(peak(164), peak(166)))
        self.assertGreater(peak(164), peak(161))
        self.assertGreater(peak(218), 1.6*peak(217))
        self.assertLess(peak(218), peak(239)*.40)
        for f in (139,203,239):
            self.assertGreater(np.abs(pcm[(f-1)*1600:(f+2)*1600]).max(), 8500)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(NightTest)
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise RuntimeError("夜景拍摄契约未满足")
