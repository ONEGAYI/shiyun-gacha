"""V30.4 制版：只拍独立物件的正射材质；不用影片摄影机渲染任何一帧。"""
from math import pi
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import filigree, mobile


def capture(scene, expose):
    camera = scene.camera
    camera.animation_data_clear()
    camera.data.animation_data_clear()
    camera.data.type = 'ORTHO'
    camera.data.dof.use_dof = False
    scene.render.use_motion_blur = False
    scene.render.use_compositing = False
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'

    def plate(name, parts, frame, center, width, density, height=None, tilt=0, turn_over=False):
        scene.frame_set(frame+1)
        # 低位桌灯只擦亮木纹。翻版时铺平的右内盖正落在它下方，不能把灯斑印死在纸上。
        scene.objects['桌畔'].hide_render = turn_over
        for ob in scene.objects:
            if ob.type != 'MESH':
                continue
            label = ob.name.removeprefix('Kitchen.').split('.')[0]
            ob.hide_render = label not in parts
            if label in wings:
                # 翻版绕纸面局部 y 轴转，裁纸时按同一轴镜像回来。
                ob.rotation_euler.y = pi if turn_over else 0
        camera.data.ortho_scale = width
        camera.rotation_euler = (tilt, 0, 0)
        camera.location = center
        scene.render.resolution_x = width*density
        scene.render.resolution_y = (height or width)*density
        expose(name)

    wings = {f'{part}{i}' for part in ('壁', '页') for i in range(4)}
    plate('front', wings | {'匣底'}, 0, (0,0,90), 60, 40)
    plate('back', wings, 0, (0,0,90), 60, 24, turn_over=True)
    plate('quay', {'江岸'}, 0, (0,3,90), 20, 46, 12)
    plate('mat', {'匣底', '江岸', '托圈'}, 221, (0,0,90), 20, 30)

    # 三层远近分开，光轴转向时窗外的人家、窗格和近灯各自移动。
    plate('hills', {'远山', '天光'}, 155, (0,-60,28), 300, 6, 104, pi/2)
    plate('window', {'窗棂', '企口', '窗档', '窗台', '槛下'}, 155,
          (0,-60,36), 222, 9, 88, pi/2)
    plate('lamp', {'笼灯', '灯骨', '吊线'}, 155, (11,-60,31), 8, 24, 12, pi/2)
    plate('table', {'桌板', '板心', '压边', '筷', '筷枕'}, 155, (0,-9,120), 172, 10, 90)
    plate('cup', {'杯'}, 70, (-16.7,-52.91068,73.21068), 10, 28, tilt=pi/4)
    # 月牙和四芒共用一张箔，落印之前没有蜡。两件独立套印，绝不包含纸翼。
    plate('moon', {'弦金', '四芒'}, 151, (0,0,60), 5, 52)
    plate('wax', {'蜜蜡'}, 151, (0,0,60), 8, 32)


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    scene = mobile.empty_stage()
    gold, waves = filigree.traces(scene)
    (folder/'gold.bin').write_bytes(gold)
    (folder/'waves.bin').write_bytes(waves)

    def render(name):
        path = folder / (name + '.png')
        scene.render.filepath = str(path)
        result = bpy.ops.render.render(write_still=True)
        if 'FINISHED' not in result or not path.is_file():
            raise RuntimeError(f'未生成 {path}: {result}')
        print('PLATE', name, flush=True)

    capture(scene, render)


if __name__ == '__main__':
    main(Path(sys.argv[sys.argv.index('--')+1]).resolve())
