"""独立读 V12 的镜头/动作，不依赖 APK 的表演导出。只通过显式命令生成审片基准。"""
import bpy
import csv
import json
import math
from pathlib import Path
import sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

scene = bpy.context.scene
file = Path(bpy.data.filepath)
flight = json.loads(file.with_name("flight.json").read_text(encoding="utf8"))
assert scene.name == "12 · 湖心留拍" and len(flight)==241 and scene.frame_end==471
out = Path(sys.argv[sys.argv.index("--")+1])
names = ["frame","cx","cy","cz","rx","ry","rz","ux","uy","uz","bx","by","bz","pixels",
         "focus","fstop","mm","starX","starY","travel","lidX","lidY","lidZ","eggX","eggY"]
def point(p):
    return p.x,p.z,-p.y
def mark(obj):
    p=world_to_camera_view(scene,scene.camera,obj.matrix_world.translation)
    return 720*p.x,1600*(1-p.y)
out.parent.mkdir(parents=True,exist_ok=True)
with out.open('x',newline='',encoding='utf8') as fp:
    w=csv.writer(fp,lineterminator='\n')
    w.writerow(names)
    for f in range(472):
        scene.frame_set(f)
        c=scene.camera
        d=c.data
        dof=d.dof
        mat=c.matrix_world
        basis=mat.to_3x3().transposed()
        camera=[*point(mat.translation),*point(basis[0]),*point(basis[1]),*point(basis[2]),d.lens*1600/d.sensor_height]
        star=flight[f] if f<=240 else {'x':-1,'y':-1,'travel':240}
        if f<=240:
            exact=[*star['camera'],*(star['axes'][j][i] for i in range(3) for j in range(3)),star['lens']/.0225]
            assert max(abs(a-b) for a,b in zip(camera,exact))<.002,(f,camera,exact)
            camera=exact
        lid=scene.objects["笼盖"]
        egg=scene.objects["蛋"]
        row=[f,*camera,dof.focus_distance if dof.use_dof else -1,dof.aperture_fstop,d.lens,star['x'],star['y'],star['travel'],
             *point(lid.matrix_world.translation),*mark(egg)]
        w.writerow([str(f)]+[format(v,'.10g') for v in row[1:]])
        if f in (0,109,115,132,152,174,182,185,193,204,218,220,221,236,239,240,242,245,246,247,248,249,250,251,252,266,279,288,320,330,334,345,348,353,361,375,378,392,412,450,471):
            diameter = camera[-1]*d.lens*.001/(dof.focus_distance*dof.aperture_fstop) if dof.use_dof else 0
            print(f,'E',tuple(round(t,3) for t in camera[:3]),'f',round(d.lens,3),'z',round(dof.focus_distance,3),'N',round(dof.aperture_fstop,3),'blur',round(diameter,2),'shutter',round(scene.render.motion_blur_shutter,3),'lid',tuple(round(t,3) for t in row[20:23]))
print('camera records',scene.frame_end+1,'shutter',scene.render.use_motion_blur,scene.render.motion_blur_position if hasattr(scene.render,'motion_blur_position') else '',dof.focus_object)
