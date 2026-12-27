"""从片中的瓷匙原网格出等比例三视图和独立的 Blender 器物文件。"""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))

import bpy
import numpy as np
from mathutils import Matrix,Vector
import film
import inkboat
import tableau as tab

PPCM=100
VIEWS={
    # 宽度与高度用厘米。图纸向右为柄端，端视图从匙尖向柄端看。
    'top':    (15,6,(0,0,1),(0,1,0)),
    'profile':(15,6,(1,0,0),(0,1,0)),
    'front':  (6, 6,(0,-1,0),(1,0,0)),
}


def model(paint):
    spoon,gloss=inkboat.trace_mesh(None,paint)
    gloss.default_value=1.
    spoon.name='一匙载舟 · 青花瓷汤匙'
    spoon.data.name='青花瓷汤匙 · 130 × 45 mm'
    spoon['说明']='与 V22 两版午餐分镜共用的高模。外廓长宽取自实物标尺，侧形参照多角度实拍拟合。'
    spoon['比例']='1 Blender 单位 = 1 cm'
    bpy.ops.file.pack_all()
    for im in bpy.data.images:
        if im.packed_file:
            im.filepath='//textures/'+Path(im.filepath).name
    return spoon


def camera(scene,cam,name,centre):
    cam.data.dof.use_dof=False
    scene.render.film_transparent=True
    scene.render.image_settings.color_mode='RGBA'
    scene.view_settings.exposure=-.17
    if name in VIEWS:
        width,height,out,right=VIEWS[name]
        cam.data.type='ORTHO'
        cam.data.ortho_scale=width
        scene.render.resolution_x=width*PPCM
        scene.render.resolution_y=height*PPCM
        cam.location=Vector(centre)+Vector(out)*26
        cam.rotation_quaternion=Matrix((right,Vector(out).cross(Vector(right)),out)).transposed().to_quaternion()
    elif name=='lacquer':
        scene.render.film_transparent=False
        scene.render.image_settings.color_mode='RGB'
        scene.render.resolution_x=960
        scene.render.resolution_y=1640
        cam.data.type='PERSP'
        cam.data.lens=111.
        cam.location=Vector(centre)+Vector((6.45,-15.65,21.7))
        direction=Vector((-.21,3.04,1.52))-cam.location
        cam.rotation_quaternion=direction.to_track_quat('-Z','Y')
        cam.data.dof.use_dof=True
        cam.data.dof.focus_distance=direction.length+.08
        cam.data.dof.aperture_fstop=.33
        scene.view_settings.exposure=.22
    else:
        raise ValueError(name)


def make(out,paint,samples,device):
    folder=out.resolve()
    folder.mkdir(exist_ok=True,parents=True)
    scene,cam=film.configure(device,samples,540,False)
    scene.cycles.adaptive_threshold=.016
    tab.daylight(study=True)
    spoon=model(paint)
    tab.area('沿口柔光',(10,1,17),(0,1,1),(1.,.94,.80),290,15,1.4)
    pts=np.array([tuple(v.co) for v in spoon.data.vertices])
    centre=(pts.max(0)+pts.min(0))/2
    extent=(pts.max(0)-pts.min(0))[[1,0,2]]*10
    print('L W H mm',extent)
    np.savetxt(folder/'size-mm.txt',extent,fmt='%.4f')
    for view in VIEWS:
        camera(scene,cam,view,centre)
        scene.render.filepath=str(folder/(view+'.png'))
        bpy.ops.render.render(write_still=True)
    camera(scene,cam,'lacquer',centre)
    tab.area('映窗',(-9,11,18),(0,2,0),(1.,.83,.66),405,7.6,2.1)
    surface=tab.grain('青绿髹漆','#09272c','#2b5358',(.049,1.14,.66),.31)
    base=tab.box('漆面底台',(0,0,-.17),(82.,92.,.34),surface)
    base.rotation_euler.z=.19
    scene.render.filepath=str(folder/'lacquer.png')
    bpy.ops.render.render(write_still=True)
    # 打包文件只带器物、底板与摄影棚。打开后可以单独选中瓷匙，无外部路径依赖。
    scene.render.filepath='//lacquer.png'
    scene.render.use_persistent_data=False
    scene.cycles.device='CPU'
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=spoon
    spoon.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/'V22-青花瓷汤匙.blend'),compress=True,relative_remap=False)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('destination',type=Path)
    ap.add_argument('atlas',type=Path)
    ap.add_argument('--samples',type=int,default=44)
    ap.add_argument('--device',default='AUTO')
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    make(args.destination,args.atlas,args.samples,args.device)
