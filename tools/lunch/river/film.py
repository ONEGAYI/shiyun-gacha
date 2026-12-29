"""在 Blender 后台按绝对帧渲染。脚本不访问手机、不修改 Blender 全局设置。"""
import sys
import argparse
from mathutils import Matrix, Vector
from pathlib import Path
import bpy
import numpy as np

BASE = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE))
sys.path.insert(1,str(BASE.parents[1]/'art/porcelain'))
sys.path.insert(2,str(BASE.parents[2]))
from tools.art.render_device import set_cpu
from motion import rig, ease, mount, frame_point, SPOON, DISH, FPS, DURATION, Camera, SENSOR
import tableau as tab


def configure(device, samples, width, motion):
    tab.clear()
    s=bpy.context.scene
    s.render.engine='CYCLES'
    if device=='CPU':
        set_cpu(s)
    else:
        pref=bpy.context.preferences.addons['cycles'].preferences
        pref.refresh_devices()
        choices=('OPTIX','CUDA','HIP','METAL') if device=='AUTO' else (device,)
        found=next((k for k in choices if any(d.type==k for d in pref.devices)),None)
        if not found and device!='AUTO':
            raise RuntimeError('渲染设备不可用：'+device)
        if found:
            pref.compute_device_type=found
            pref.refresh_devices()
            for d in pref.devices:
                d.use=d.type==found
                if d.use:print('RENDER',d.type,d.name,flush=True)
            s.cycles.device='GPU'
    s.cycles.samples=samples
    s.cycles.max_bounces=5
    s.cycles.glossy_bounces=2
    s.cycles.diffuse_bounces=2
    s.cycles.transmission_bounces=4
    s.cycles.transparent_max_bounces=6
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=True
    s.cycles.adaptive_threshold=.035
    s.cycles.sample_clamp_indirect=4.5
    s.cycles.use_animated_seed=False
    s.cycles.blur_glossy=.4
    s.render.use_persistent_data=True
    s.render.use_motion_blur=motion
    s.render.motion_blur_shutter=.34
    s.render.resolution_x=width
    s.render.resolution_y=round(width*20/9)
    s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.compression=10
    s.render.film_transparent=False
    s.view_settings.view_transform='AgX'
    s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.35
    s.render.fps=FPS
    data=bpy.data.cameras.new('水榭摄影机')
    cam=bpy.data.objects.new('Tracking',data)
    bpy.context.collection.objects.link(cam)
    cam.rotation_mode='QUATERNION'
    data.sensor_fit='HORIZONTAL'
    data.sensor_width=SENSOR
    data.clip_start=.015
    data.clip_end=12000.
    data.dof.aperture_blades=8
    data.dof.use_dof=True
    s.camera=cam
    return s,cam


def point(camera, eye, t=0, focus=None, fstop=None):
    camera.location=eye.eye
    q=Matrix(eye.basis()).transposed().to_quaternion()
    if q.dot(camera.rotation_quaternion)<0:
        q.negate()
    camera.rotation_quaternion=q
    camera.data.lens=eye.lens
    dof=camera.data.dof
    dof.focus_distance=focus if focus is not None else np.linalg.norm(eye.aim-eye.eye)
    if fstop is None:
        # 厘米场景；窗外先看远岸，进屋再把焦点留给近处食器。
        fstop=.22 if eye.eye[1]<-65 else .086
    dof.aperture_fstop=fstop


def keys(camera,i):
    camera.keyframe_insert('location',frame=i)
    camera.keyframe_insert('rotation_quaternion',frame=i)
    camera.data.keyframe_insert('lens',frame=i)
    for item in ('focus_distance','aperture_fstop'):
        camera.data.dof.keyframe_insert(item,frame=i)


def camera_frame(cam, shot, t):
    view=rig(shot,t)
    dist=np.linalg.norm(view.aim-view.eye)
    to_dish=mount(t,DISH)+[0,0,5.9]-view.eye
    to_spoon=mount(t,SPOON)+[0,0,.46]-view.eye
    look=-view.basis()[2]
    hero=to_dish@look
    boat=to_spoon@look
    if shot=='A':
        focus=max(2.,boat)+(hero-max(2.,boat))*ease(t,5.55,6.52)
        stop=.32-.239*ease(t,4.44,5.78)+.50*(1-ease(t,4.53,4.92))
    else:
        focus=dist+(boat-dist)*ease(t,5.36,6.12)
        focus+=(hero-focus)*ease(t,6.10,6.52)
        stop=.22-.139*ease(t,4.59,6.15)
        # 擦过窗框前，近叶仍是观众的注视点。进屋后才逐渐让焦点交给实物。
        stop+=.58*ease(t,4.03,4.27)*(1-ease(t,4.72,5.76))
        stop+=.39*ease(t,4.08,4.28)*(1-ease(t,4.98,5.75))
    point(cam,view,t,max(2.,focus),stop+.051*ease(t,6.24,7.74))


def build(opts):
    s,cam=configure(opts.device,opts.samples,opts.width,not opts.no_blur)
    tray=tab.table()
    if not opts.bare:
        import teahouse
        teahouse.build()
        if opts.check:
            import test_teahouse
            test_teahouse.check()
    if not opts.empty:
        import wontons
        wontons.build(bpy.data.objects['Vessel'])
        bpy.context.view_layer.update()
        if opts.check:
            import test_wontons
            test_wontons.check(bpy.data.objects['Vessel'])
    if opts.boat:
        import inkboat
        boat=inkboat.build(bpy.data.objects['Boat'],opts.boat)
    else:
        boat=None
    tab.daylight()
    bpy.context.view_layer.update()
    print('BUILD',len(s.objects),'objects',flush=True)
    return s,cam,tray,boat


def expose(s, cam, tray, boat, opts):
    frames=sorted(set(opts.frames)) if opts.frames else list(range(opts.start,opts.stop))
    assert frames and min(frames)>=0 and max(frames)<round(FPS*DURATION)
    folder=opts.out.resolve()
    folder.mkdir(exist_ok=True,parents=True)
    if not opts.empty:
        import wontons
    for i in range(frames[0]-1,frames[-1]+2):
        t=i/FPS
        tab.set_tray(tray,t)
        tray.keyframe_insert('location',frame=i)
        tray.keyframe_insert('rotation_euler',frame=i)
        camera_frame(cam,opts.shot,t)
        keys(cam,i)
        if not opts.empty:
            wontons.animate(bpy.data.objects['Vessel'],i)
        if boat:
            boat.animate(i,opts.shot)
    # 连续渲染常驻场景，分散的审片帧按其原时刻单独渲染。
    s.frame_start=frames[0]
    s.frame_end=frames[-1]
    s.frame_set(frames[0])
    s.render.filepath=str(folder/(opts.shot+'-####'))
    if opts.save:
        bpy.ops.wm.save_as_mainfile(filepath=str(folder/(opts.shot+'.blend')),copy=True)
    if opts.frames:
        for i in frames:
            s.frame_set(i)
            s.render.filepath=str(folder/f'{opts.shot}-{i:04d}.png')
            bpy.ops.render.render(write_still=True)
            print('OK',opts.shot,i,flush=True)
    else:
        bpy.ops.render.render(animation=True)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('shot',choices=['A','B'])
    p.add_argument('out',type=Path)
    p.add_argument('--frames',type=int,nargs='+')
    p.add_argument('--start',type=int)
    p.add_argument('--stop',type=int,default=int(DURATION*FPS))
    p.add_argument('--samples',type=int,default=22)
    p.add_argument('--width',type=int,default=540)
    p.add_argument('--device',default='AUTO')
    p.add_argument('--bare',action='store_true')
    p.add_argument('--empty',action='store_true')
    p.add_argument('--no-blur',action='store_true')
    p.add_argument('--boat',type=Path)
    p.add_argument('--save',action='store_true')
    p.add_argument('--check',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.start is None:
        args.start={'A':258,'B':186}[args.shot]
    expose(*build(args),args)


if __name__=='__main__':
    main()
