"""Blender 5.3 · 《折夜成席》V28 / V30独立烘焙入口。出无依赖场景、纯拟音 WAV 和 0 起帧序列。"""
import argparse
from math import pi
from pathlib import Path
import sys

import bpy

# Blender 的嵌入式解释器不继承外层 python -B。借用别的工坊时不向其写入缓存。
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.fold import dinner, foley28, paper, room, score, seal
from tools.sparrow import film


def scene(width, samples):
    s = film.setup(width, samples)
    s.name = '折夜成席'
    s.world.name = '入夜'
    s.world.color = (.094, .112, .148)
    s.frame_end = score.COUNT
    s.render.fps = score.FPS
    s.render.resolution_y = width*16//9
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = .26
    s.render.filepath = '//frames/'
    s.view_settings.exposure = .18
    s.camera.rotation_mode = 'XYZ'
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            view = area.spaces.active
            view.region_3d.view_perspective = 'CAMERA'
            view.shading.color_type = 'MATERIAL'
            view.overlay.show_overlays = False
    return s


def bake(s, actors=None, optics=None):
    if actors is None:
        actors = [room.bind(), paper.bind(), seal.bind(), dinner.bind()]
    cam = s.camera
    for f in range(score.COUNT):
        for actor in actors:
            actor(f)
        view = score.camera(f)
        cam.location = view.eye
        cam.rotation_euler = (pi/2-view.pitch, 0, view.az)
        cam.data.lens = view.mm
        # 收纸时看清整幅剪纸；月落与碗升起时，留形而化开身后的点灯。
        aperture = .147 - .082*score.ramp(f, 27, 91) + .047*score.pulse(f, 168, 193, 219)
        focus = view.focus
        if optics is not None:
            focus, aperture = optics(f, focus, aperture)
        cam.data.dof.focus_distance = focus
        cam.data.dof.aperture_fstop = aperture
        cam.keyframe_insert('location',frame=f+1)
        cam.keyframe_insert('rotation_euler',frame=f+1)
        cam.data.keyframe_insert('lens',frame=f+1)
        cam.data.dof.keyframe_insert('focus_distance',frame=f+1)
        cam.data.dof.keyframe_insert('aperture_fstop',frame=f+1)

    for label, f in [('水乡',0),('收左',20),('收右',34),('合下角',108),('合上角',135),
                     ('落月',score.PRESS),('悬停',156),('启印',171),('扑平',score.SLAP),
                     ('托起',221),('落瓷',score.CHINA),('入席',271)]:
        s.timeline_markers.new(label,frame=f+1)
    s.frame_set(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--width',type=int,default=720)
    parser.add_argument('--samples',type=int,default=16)
    parser.add_argument('--night', action='store_true', help='V30 纸雕夜宴，默认仍出 V28 灰模')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--frames',type=int,nargs='+')
    mode.add_argument('--export-only',action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if args.width < 9 or args.width % 9 or args.samples < 1:
        parser.error('宽度应为 9 的正整数倍，采样数至少为 1')
    frames = args.frames or range(score.COUNT)
    if any(f not in range(score.COUNT) for f in frames):
        parser.error('影片帧号应在 0..299 内')

    out = args.folder.resolve()
    out.mkdir(parents=True,exist_ok=True)
    s = scene(args.width,args.samples)
    if args.night:
        from tools.fold import acoustics, amber, braise, parlour, vellum
        version = 'V30'
        parlour.light(s)
        bake(s, [parlour.bind(), vellum.bind(), amber.bind(), braise.bind()], optics=parlour.close_focus)
        acoustics.write(out/(version+'.wav'))
        bpy.ops.file.pack_all()
    else:
        version = 'V28'
        bake(s)
        foley28.write(out/(version+'.wav'))
    result = bpy.ops.wm.save_as_mainfile(filepath=str(out/(version+'.blend')),compress=True)
    if 'FINISHED' not in result:
        raise RuntimeError(result)
    print('SAVED',out,flush=True)
    if not args.export_only:
        for f in frames:
            s.frame_set(f+1)
            s.render.filepath = str(out/f'{f:04d}.png')
            result = bpy.ops.render.render(write_still=True)
            if 'FINISHED' not in result:
                raise RuntimeError(result)
            print('FRAME',f,flush=True)


if __name__ == '__main__':
    main()
