"""Blender 5.3: 烘焙独立可拖帧的源场景和摄影，或直接取景。"""
import argparse
from pathlib import Path
import sys
from math import radians
import bpy
from mathutils import Vector, Quaternion

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parents[2]))
import curtain
from motion import camera, pose, FPS, COUNT, step
from tools.art.render_device import cpu_requested, set_cpu


def optix(s):
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX'
    pref.refresh_devices()
    for d in pref.devices:
        d.use=d.type=='OPTIX'
        if d.use:
            print('CYCLES OPTIX',d.name,flush=True)
    if not any(d.use for d in pref.devices):
        raise RuntimeError("当前机器未检测到 OptiX 设备")
    s.cycles.device='GPU'
    s.cycles.denoiser='OPTIX'


def setup(width,samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.render.engine='CYCLES'
    if cpu_requested():
        set_cpu(s)
    else:
        optix(s)
    s.cycles.samples=samples
    s.cycles.max_bounces=4
    s.cycles.diffuse_bounces=2
    s.cycles.glossy_bounces=2
    s.cycles.transparent_max_bounces=6
    s.cycles.use_denoising=True
    s.cycles.sample_clamp_indirect=3.0
    s.cycles.use_animated_seed=False
    s.render.use_persistent_data=True
    s.render.use_motion_blur=False
    s.render.resolution_x=width
    s.render.resolution_y=round(width*20/9)
    s.render.resolution_percentage=100
    s.render.fps=FPS
    s.frame_start=1
    s.frame_end=COUNT
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.compression=12
    s.render.image_settings.color_mode='RGB'
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.4
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=.01
    s.world=bpy.data.worlds.new('清晨的天光')
    s.world.color=(.27,.30,.35)
    data=bpy.data.cameras.new('窗边')
    cam=bpy.data.objects.new('摄影机',data)
    bpy.context.collection.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=36
    data.clip_start=.04
    data.clip_end=650
    data.dof.use_dof=True
    data.dof.aperture_blades=8
    data.dof.aperture_fstop=.26
    s.camera=cam
    return s


def softbox(name,xyz,at,power,radius,color):
    data=bpy.data.lights.new(name,'AREA')
    data.energy=power
    data.shape='DISK'
    data.size=radius
    data.color=color
    light=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(light)
    light.location=xyz
    light.rotation_euler=(Vector(at)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()


def facade():
    # 关住窗下及两边的视线，跌出窗台时不能从外面看到桌腿。
    mat=bpy.data.materials.new('石灰墙')
    mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.39,.405,.415,1)
    for x,z,w,h in ((0,-67,440,126),(-121,45,178,102),(135,45,166,102),(0,154,440,120)):
        bpy.ops.mesh.primitive_cube_add(size=1,location=(x,2,z))
        obj=bpy.context.object
        obj.name='窗外粉墙'
        obj.scale=(w,7,h)
        obj.data.materials.append(mat)


def lamps():
    softbox('窗前柔光',(-46,-49,78),(-1,-7,26),57000,38,(1,.965,.92))
    softbox('晨霜',(38,-24,57),(0,-6,25),30500,24,(.79,.89,1))
    softbox('窗内的暖气',(31,79,56),(0,32,0),83000,33,(1,.84,.66))
    softbox('照亮后墙的天光',(-25,131,89),(9,182,45),31000,65,(1,.97,.93))
    softbox('桌上一缕光',(-34,14,61),(0,40,1),42000,23,(1,.96,.90))


def aim(cam,t):
    eye,target,lens,roll=camera(t)
    line=Vector(target)-Vector(eye)
    q=line.to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(roll))
    if q.dot(cam.rotation_quaternion)<0:
        q.negate()
    cam.location=eye
    cam.rotation_quaternion=q
    cam.data.lens=lens
    # 过带不追焦，进屋后焦点先让给回头的雀，再落回盘沿。
    focus=line.length
    if 6.3<t<7.45:
        peek=step(t,6.32,6.68)-step(t,6.92,7.42)
        focus+=(max(12.,(Vector(pose(t).body)-Vector(eye)).length)-focus)*peek
    cam.data.dof.focus_distance=focus


def bake(s,actors):
    # 只给会动的物体打键，避免给整间屋子留下大量静态曲线。
    def state(o):
        rot='rotation_quaternion' if o.rotation_mode=='QUATERNION' else 'rotation_euler'
        return {k:tuple(getattr(o,k)) for k in ('location',rot,'scale')}
    before={o:state(o) for o in s.objects if o.type!='LIGHT'}
    moving=set()
    def set_time(t):
        p=pose(t)
        for update in actors:
            update(p)
        aim(s.camera,t)
    for f in range(COUNT):
        set_time(f/FPS)
        for o,base in before.items():
            for k,v in state(o).items():
                if v!=base[k]:
                    moving.add((o,k))
    for f in range(COUNT):
        set_time(f/FPS)
        for o,k in moving:
            o.keyframe_insert(k,frame=f+1)
        s.camera.data.keyframe_insert('lens',frame=f+1)
        s.camera.data.dof.keyframe_insert('focus_distance',frame=f+1)
    for name,frame in [('落脚',24),('催饭',51),('脱扣',82),('失足',94),('最后一爪',108),
                       ('失手',130),('风从屋内来',146),('掠镜',185),('偷看',203),('早餐',239)]:
        s.timeline_markers.new(name,frame=frame+1)
    s.frame_set(1)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('--width',type=int,default=540)
    ap.add_argument('--samples',type=int,default=16)
    ap.add_argument('--frames',type=int,nargs='+')
    ap.add_argument('--save',action='store_true')
    ap.add_argument('--cloth-only',action='store_true')
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    args.folder.mkdir(parents=True,exist_ok=True)
    s=setup(args.width,args.samples)
    lamps()
    facade()
    curtain.build()
    actors=[]
    if not args.cloth_only:
        import joinery, kitchen, feather
        actors=[joinery.build(),kitchen.build(),feather.build()]
    bake(s,actors)
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.folder/'V24.blend'),compress=True)
    for f in args.frames or range(COUNT):
        if not 0<=f<COUNT:
            raise ValueError(f)
        s.frame_set(f+1)
        s.render.filepath=str(args.folder/f'{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print('FRAME',f,flush=True)

if __name__=='__main__':
    main()
