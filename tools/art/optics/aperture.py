"""用原始 V12 场景生成手机景深表。单位为世界距离、弥散圆直径（1600px 画高）、曝光帧数。"""
import bpy
from math import exp
import os
from pathlib import Path
from struct import pack

scene = bpy.context.scene
assert scene.name == '12 · 湖心留拍' and scene.render.fps == 60
BUILD = Path(__file__).resolve().parents[3] / 'app/build'
stage = Path(os.environ.get('SHIYUN_STAGE', BUILD / 'generated/shiyun/assets/stage'))
stage.mkdir(parents=True, exist_ok=True)


def shutter(frame):
    # V12/scene.py:render()：俯冲时缩短曝光，两端接回原片。
    def ramp(a,b):
        t = max(0.,min(1.,(frame-a)/(b-a)))
        return (3-2*t)*t*t
    if frame >= 252:
        return scene.render.motion_blur_shutter
    pulse = exp(-((frame-192)/10.7)**2)
    coverage = ramp(108,130)*ramp(221,211)
    return (.44-.115*exp(-((frame-186)/13)**2))*(1-coverage)+(.46-.264*pulse)*coverage


def sample(frame):
    scene.frame_set(frame)
    cam = scene.camera.data
    assert cam.sensor_fit == 'VERTICAL' and cam.dof.use_dof and not cam.dof.focus_object
    focus = cam.dof.focus_distance
    diameter = .001 * cam.lens / cam.dof.aperture_fstop
    far_circle = diameter * (1600*cam.lens/cam.sensor_height) / focus
    return pack('<fff', focus, far_circle, shutter(frame))


data = b''.join(sample(n) for n in range(472))
(stage/'optics.bin').write_bytes(data)
print('V12 focus, aperture and exposure: 472 samples,',len(data),'bytes')
