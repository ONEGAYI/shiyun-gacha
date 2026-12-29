"""用 Blender 本身检查构建机的设备和画质设置，不烘焙整片。"""
import os
from pathlib import Path
import shutil
import subprocess
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[2]
BLENDER = os.environ.get('BLENDER', 'blender')


@unittest.skipUnless(shutil.which(BLENDER), '需 Blender 5.3.1')
class BakeDeviceTest(unittest.TestCase):
    def check_scene(self, script, *args):
        code = """\
import sys
import bpy
sys.dont_write_bytecode = True
sys.path.insert(0, '.')

def check_cpu(scene, samples):
    cycles = scene.cycles
    assert cycles.device == 'CPU', cycles.device
    assert cycles.use_denoising and cycles.denoiser == 'OPENIMAGEDENOISE', cycles.denoiser
    assert not cycles.denoising_use_gpu
    assert scene.render.compositor_device == 'CPU', scene.render.compositor_device
    assert cycles.samples == samples
"""
        result = subprocess.run(
            [BLENDER, '-b', '--factory-startup', '--disable-autoexec', '-noaudio', *args,
             '--python-exit-code', '1', '--python-expr', code + textwrap.dedent(script)],
            cwd=ROOT, env=dict(os.environ, SHIYUN_RENDER_DEVICE='CPU'),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_fold_uses_cpu_without_losing_motion_blur_or_candlelight(self):
        self.check_scene("""
            from tools.fold import mobile
            scene = mobile.empty_stage()
            check_cpu(scene, 32)
            assert (scene.render.resolution_x, scene.render.resolution_y) == (540, 960)
            assert scene.render.use_motion_blur and scene.render.use_compositing
            assert scene.render.image_settings.quality == 92
        """)

    def test_master_scene_does_not_keep_its_optix_denoiser(self):
        for part in ('assets', 'players'):
            with self.subTest(part=part):
                self.check_scene(f"""
                    import os, runpy, tempfile
                    from unittest.mock import patch
                    with tempfile.TemporaryDirectory() as work, patch.object(bpy, 'ops') as ops:
                        os.environ['SHIYUN_WORK'] = work
                        ops.render.render.side_effect = lambda **kw: check_cpu(bpy.context.scene, 12)
                        runpy.run_path('tools/art/{part}/bake.py')
                        assert ops.render.render.called
                """, 'art/scene/scene.blend')

    def test_river_does_not_probe_gpus_in_cpu_mode(self):
        self.check_scene("""
            from tools.lunch.river import mobile, film
            opts = mobile.settings(None)
            assert opts.device == 'CPU', opts.device
            scene, _ = film.configure(opts.device, opts.samples, opts.width, not opts.no_blur)
            check_cpu(scene, 6)
            assert (scene.render.resolution_x, scene.render.resolution_y) == (540, 1200)
            assert not scene.render.use_motion_blur
        """)


if __name__ == '__main__':
    unittest.main()
