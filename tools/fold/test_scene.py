"""用 Blender 后台重开交付的 .blend 后运行。检查烘焙结果，不重算场景。"""
from math import dist
from pathlib import Path
import sys
import wave

import numpy as np


def verify():
    sys.dont_write_bytecode = True
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from tools.fold import score

    s = bpy.context.scene
    assert s.render.engine == 'CYCLES'
    assert (s.frame_start, s.frame_end, s.render.fps) == (1, 300, 30)
    assert s.render.resolution_x * 16 == s.render.resolution_y * 9
    with wave.open(str(Path(bpy.data.filepath).with_suffix('.wav')), 'rb') as f:
        assert f.getparams()[:4] == (2, 2, 48000, 480000)
    obj = s.objects
    # 远端尖角扣下时，窗边吊灯不能和月牙粘成一团。
    for f in range(82, 127):
        camera = score.camera(f)
        moon = score.moon(f)
        x, y = camera.project(moon.xyz)
        for lamp in (o for o in s.objects if '笼灯' in o.name):
            u, v = camera.project(lamp.location)
            dx, dy = abs(u-x), abs(v-y)*16/9
            assert dx > .125 or dy > .143, (f, lamp.name, dx, dy)
    for f in (0, 41, 73, 94, 116, 136, 139, 150, 170, 180, 187, 193, 198, 203, 213, 223, 239, 299):
        s.frame_set(f+1)
        b = Vector((0, 0, score.bed(f)))
        for point in (b, Vector(score.moon(f).xyz), Vector(score.meal(f).xyz)):
            u, v, z = world_to_camera_view(s, s.camera, point)
            assert z > 0 and dist(score.camera(f).project(point), (u, 1-v)) < .0001, f
        assert dist(obj['月牙'].matrix_world.translation, score.moon(f).xyz) < .001
        assert dist(obj['食器'].matrix_world.translation, score.meal(f).xyz) < .001
        for i in range(4):
            wall = obj[f'壁{i}'].matrix_world
            lid = obj[f'页{i}'].matrix_world
            p = score.page(i, f)
            assert dist(wall @ Vector((0, p.height, 0)), lid.translation) < .001
            assert dist(lid @ Vector((0, 9.9, 0)), b + Vector(p.at(0, 9.9, lid=True))) < .001

    # 在匣中检查所有食物轮廓。脚圈落座不漂浮、盘沿和最高的葱花不穿纸。
    for f in (170, 203, 239, 299):
        s.frame_set(f+1)
        cloud = []
        for o in obj['食器'].children_recursive:
            if o.type != 'MESH':
                continue
            xyz = np.empty(3*len(o.data.vertices), np.float32)
            o.data.vertices.foreach_get('co', xyz)
            m = np.array(o.matrix_world)
            cloud.append(xyz.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3])
        pts = np.vstack(cloud)
        pts[:, 2] -= score.bed(f)
        print(f, '器皿及饭菜', pts.min(0), pts.max(0))
        assert abs(pts[:, 2].min() - .24) < .001
        assert pts[:, 2].max() < 8.04
        assert np.max(np.linalg.norm(pts[:, :2], axis=1)) < 9.65
        assert dist(obj['托圈'].matrix_world.translation, obj['食器'].matrix_world.translation) < .001
    print('V28 SCENE OK', flush=True)


if __name__ == '__main__':
    verify()
