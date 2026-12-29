"""在 V12 实景上分区曝光。保留原灯、反照与接触阴影，不保存 blend。"""
from math import pi, sin, cos
import os
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.art.render_device import cpu_requested, set_cpu

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
CACHE = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'assets'
CACHE.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
scene.frame_set(196)
bamboo = bpy.data.collections['01 · 竹笼与早餐']
for o in scene.objects:
    if o.type == 'LIGHT':
        if o.name.startswith('08 · '):  # 追光另由 Android 实时演算
            o.hide_render = True
    elif o.name not in bamboo.objects or o.name == '落点替身':
        o.visible_camera = False

camera = bpy.data.objects.new('分区正投影', bpy.data.cameras.new('烘焙'))
scene.collection.objects.link(camera)
scene.camera = camera
camera.data.type = 'ORTHO'
scene.render.engine = 'CYCLES'
if cpu_requested():
    set_cpu(scene)
else:
    scene.cycles.device = 'CPU'
scene.cycles.samples = 12
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = True
scene.render.use_motion_blur = False
scene.render.use_persistent_data = True
scene.render.film_transparent = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.image_settings.color_depth = '8'

def expose(name, w, h, size, target, right, up, hide):
    for ob in bamboo.objects:
        if ob.type == 'MESH' and ob.name != '落点替身':
            ob.visible_camera = not ob.name.startswith(hide)
    back = Vector(right).cross(Vector(up))
    camera.matrix_world = Matrix((right, up, back)).transposed().to_4x4()
    camera.location = Vector(target) + 4 * back
    camera.data.ortho_scale = size
    scene.render.resolution_x, scene.render.resolution_y = w, h
    scene.render.filepath = str(CACHE / (name + '.png'))
    bpy.ops.render.render(write_still=True)

x = (1, 0, 0)
y = (0, 1, 0)
z = (0, 0, 1)
expose('lid', 1664, 1664, 2.10, (0, 0, 0), x, y, ('提梁',))
expose('arch', 624, 320, .4, (0, 0, 1.123), x, z, ('盖', '内', '交错', '竹盖', '藤缚', '竹销'))
expose('arch_top', 624, 128, .4, (0, 0, 0), x, y, ())
expose('cord', 384, 416, .35, (0, 0, .37), x, z, ())
for i in range(6):
    a = pi * i / 3
    expose('side%d' % i, 340, 368, 1.2, (0, 0, .55), (cos(a), sin(a), 0), z,
           ('绳结', '垂绳', '尾结', '绳头', '结芯', '提梁'))
