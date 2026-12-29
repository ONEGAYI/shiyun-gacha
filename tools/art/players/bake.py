"""只烘静止的盖底和空屉。盘足和主角的接触影由 models.mat 负责。"""
import os
from pathlib import Path
import sys
import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.art.render_device import cpu_requested, set_cpu

BUILD = Path(__file__).resolve().parents[3] / 'app/build'
cache = Path(os.environ.get('SHIYUN_WORK', BUILD / 'tmp/shiyun/bamboo')) / 'players'
cache.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
bamboo = bpy.data.collections["01 · 竹笼与早餐"]
camera = bpy.data.objects.new("正交采样", bpy.data.cameras.new("正交"))
scene.collection.objects.link(camera)
camera.data.type = "ORTHO"
scene.render.engine = "CYCLES"
if cpu_requested():
    set_cpu(scene)
else:
    scene.cycles.device = "CPU"
scene.cycles.samples = 12
scene.cycles.max_bounces = 3
scene.cycles.use_denoising = True
scene.render.use_motion_blur = False
scene.render.film_transparent = True
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.image_settings.color_depth = "8"


def expose(n, target, name, size, pixels):
    scene.frame_set(n)
    scene.camera = camera
    for o in scene.objects:
        if o.type == "LIGHT":
            if o.name.startswith("08 · "):
                o.hide_render = True
        elif o.type not in ("CAMERA", "EMPTY"):
            # 提梁在母版里贯穿了篾面。背拍时排除梁脚及其投影，避免烙下两个黑点。
            o.visible_camera = (o.name in bamboo.objects and o.parent == scene.objects[target])
            if o.name.startswith("提梁") or (o.parent and o.parent.name in ("瓷碟与早餐", "蛋的支点")):
                o.hide_render = True
    m = scene.objects[target].matrix_world
    right, _, cross = m.to_3x3().col
    up = cross if name == "underside" else -cross
    back = right.cross(up)
    camera.matrix_world = Matrix((right, up, back)).transposed().to_4x4()
    camera.location = m.translation + back * 4
    camera.data.ortho_scale = size
    scene.render.resolution_x = scene.render.resolution_y = pixels
    scene.render.filepath = str(cache / (name + ".png"))
    bpy.ops.render.render(write_still=True)


expose(300, "笼盖", "underside", 2.10, 1792)
expose(374, "蒸笼", "empty", 2.08, 1280)
