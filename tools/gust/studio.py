"""Blender 离线动作参考。保留 24 版的餐桌与照明标尺，其余沿用新摄影表。"""
import argparse
from pathlib import Path
from math import radians, sin, cos
import sys
import bpy
from mathutils import Vector, Quaternion

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'sparrow')]
import film
import kitchen
import lens
import cues


def scene(width,samples):
    s=film.setup(width,samples)
    s.render.resolution_y=round(width*lens.H/lens.W)
    s.frame_end=lens.COUNT
    s.render.fps=lens.FPS
    s.render.use_motion_blur=True
    s.render.motion_blur_shutter=.28
    s.camera.data.dof.aperture_fstop=.3
    film.lamps()
    film.softbox('石沿下的反光',(-25,-34,-18),(1,-15,-3),6200,26,(.78,.9,1.))
    return s


def traces():
    """由台上翻出的银杏落叶、落脚时的水花。"""
    ochre=kitchen._clay('Leaf',(.56,.47,.31))
    pearl=kitchen._clay('Dew',(.68,.77,.80))
    bs=next(n for n in pearl.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    bs.inputs['Roughness'].default_value=.15
    verts=[(0,0,0)]
    for i in range(-16,17):
        r=radians(i*4.3)
        l=2.25-.55*(1-min(1,abs(i)/3))+.08*cos(2*i)
        verts.append((l*sin(r),l*cos(r),.17+.07*sin(2*i)))
    verts.extend([(-.065,.1,0),(.065,.1,0),(.14,-1.6,0),(.05,-1.6,0)])
    leaf=kitchen._mesh('Ginkgo',(0,0,0),verts,[(0,i+1,i) for i in range(1,33)]+[(34,35,36,37)],ochre)
    drops=[]
    for i in range(10):
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2)
        obj=bpy.context.object
        obj.name='Spray.%d'%i
        obj.data.materials.append(pearl)
        drops.append(obj)

    def show(t):
        x,y,z,a=cues.leaf(t)
        leaf.location=(x,y,z)
        leaf.rotation_euler=(radians(65*lens.step(t,2.78,3.36)),.38*sin(t*11)*lens.step(t,2.8,3.5),radians(a))
        for i,o in enumerate(drops):
            x,y,z,r=cues.droplet(t,i)
            o.location=(x,y,z)
            o.scale=(r,r,r*1.24)
    return show


def camera(cam,t):
    eye,aim,mm,roll=lens.lens(t)
    line=Vector(aim)-Vector(eye)
    q=line.to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(roll))
    if q.dot(cam.rotation_quaternion)<0:
        q.negate()
    cam.location=eye
    cam.rotation_quaternion=q
    cam.data.lens=mm
    cam.data.dof.focus_distance=line.length


def bake(s,actors):
    def play(t):
        for actor in actors:
            actor(t)
        camera(s.camera,t)

    state={}
    for obj in s.objects:
        if obj.type not in ('LIGHT',):
            rot='rotation_quaternion' if obj.rotation_mode=='QUATERNION' else 'rotation_euler'
            for key in ('location',rot,'scale'):
                state[obj,key]=tuple(getattr(obj,key))
    moving=set()
    for f in range(lens.COUNT):
        play(f/lens.FPS)
        for (o,key),v in state.items():
            if (o,key) not in moving and tuple(getattr(o,key))!=v:
                moving.add((o,key))
    for f in range(lens.COUNT):
        play(f/lens.FPS)
        for o,key in moving:
            o.keyframe_insert(key,frame=f+1)
        s.camera.data.keyframe_insert('lens',frame=f+1)
        s.camera.data.dof.keyframe_insert('focus_distance',frame=f+1)
    for label,f in [('入画',0),('催饭',45),('滑水',79),('勾住',99),('再抢一次',122),
                    ('脱手',132),('风起',144),('外开',157),('扒回',183),('风满画屏',192),
                    ('越过窗框',211),('揭晓',231),('停在桌上',278)]:
        s.timeline_markers.new(label,frame=f+1)
    s.frame_set(1)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('--width',type=int,default=540)
    ap.add_argument('--samples',type=int,default=16)
    ap.add_argument('--frames',type=int,nargs='+')
    ap.add_argument('--save',action='store_true')
    args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
    folder=args.folder.resolve()
    folder.mkdir(parents=True,exist_ok=True)
    import garden,tumble,veil
    s=scene(args.width,args.samples)
    kitchen.build()
    actors=[garden.build(),tumble.build(),traces()]
    veil.build()
    bake(s,actors)
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/'V26.blend'),compress=True)
    for f in args.frames or range(lens.COUNT):
        if not 0<=f<lens.COUNT:
            raise ValueError(f)
        s.frame_set(f+1)
        s.render.filepath=str(folder/f'{f:04d}.png')
        bpy.ops.render.render(write_still=True)
        print('frame',f,flush=True)


if __name__=='__main__':
    main()
