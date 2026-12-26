"""签墙食器：复用早市造型，按同一灯位渲染七个连续的透明正交视角。运行见 build_feast.ps1。"""
import argparse
from math import cos, hypot, radians, sin, tan, tau
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Vector
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
import studio
from check_feast import sweep
from kitchen import Kitchen
from recipes import MENU, Recipe, dish

SOY = Recipe('feast', 'soy_milk', '热豆浆', '青瓷杯，豆乳微沫', '饮品')
SHEET = ('tea_egg', SOY.slug, *(row.slug for row in MENU))


def soy_milk():
    """另备日常杯装饮品；下方瓷托、杯把和浆面与杯身刚性同行。"""
    k=Kitchen()
    k.plate(16)
    k.lathe('青釉 · 豆浆杯',[(0,.22),(2.52,.22),(2.58,.025),(2.89,.025),
             (2.98,.27),(3.42,.54),(3.73,1.35),(3.88,2.42),(4.02,5.1),
             (4.07,6.63),(4.12,6.89),(4.1,6.96),(4.05,7.01),(3.94,7.01),
             (3.89,6.91),(3.86,6.45),(3.71,3.25),(3.49,1.47),(2.5,.48),(0,.48)],
            lambda x,y,z:k.mix('a7c7c7','fff7e0',.28+.12*z),seg=96,rough=.24)
    for mark,a,b,color in (
            ('描金口',(4.121,6.89),(4.055,7.019),'ae7748'),
            ('青弦纹',(4.055,5.81),(4.061,5.99),'21466a'),
            ('靛青线',(4.05,5.67),(4.052,5.72),'316083'),
            ('青弦纹',(3.91,2.72),(3.915,2.82),'14426a')):
        k.lathe(mark,[a,b],color,seg=96,rough=.23)
    # 釉下竹叶：曲线沿杯身展开，叶尖收笔，轻微深浅差异模拟青花分水。
    def stroke(x,z,dx,dz,width,bend,color):
        def point(u,v):
            wave=bend*sin(u*3.14159265)+(v-.5)*width*(.02+sin(u*3.14159265)**.78)
            a=-1.46+(x+dx*u-wave*dz/hypot(dx,dz))/4
            h=z+dz*u+wave*dx/hypot(dx,dz)
            r=3.88+.14*(min(h,5.1)-2.42)/2.68+.05*max(0,h-5.1)/1.53+.009
            return (r*cos(a),r*sin(a),h)
        k.grid('青弦纹 · 竹影',20,3,point,color,wrap_u=False,rough=.23)

    stroke(-2.8,3.1,3.94,1.58,.086,-.18,'224867')
    for args in [(-1.93,3.29,.88,1.49,.31,.18),(-1.14,3.61,-.27,1.56,.39,.13),
                 (-.7,3.84,.68,1.28,.33,-.1),(-.34,3.91,.92,-.78,.28,.14),
                 (.24,4.17,1.95,-.81,.44,.22),(.78,4.51,1.68,-.11,.26,.12),
                 (1.,4.65,1.46,.79,.32,-.16)]:
        stroke(*args,lambda x,y,z:k.mix('1a3960','478b9f',.57+.36*cos(3*x+z)))
    angles=[i/32*3.14159265 for i in range(33)]
    k.tube('青釉 · 把手',[(3.68+2.82*sin(a),0,3.46+1.98*cos(a)) for a in angles],
           [.34+.14*cos(a)**4 for a in angles],'eee9d9',sides=16,rough=.23)
    k.lathe('豆浆',[(0,6.),(3.86,6.),(3.89,6.47),(3.73,6.42),(3.41,6.39),(0,6.39)],
            lambda x,y,z:k.mix('fff0c5','daae71',(hypot(x,y)-3.44)*1.44),seg=96,rough=.23)
    foam=[]
    for center,spread,count in ((2.09,.78,69),(-.62,.46,23),(.31,.14,9)):
        for _ in range(count):
            a=k.rng.uniform(center-spread,center+spread)
            r=3.61-k.rng.random()**2*.66
            s=k.rng.uniform(.034,.135)
            x,y=r*cos(a),r*sin(a)
            if any(hypot(x-u,y-v)<s+t for u,v,t in foam):
                continue
            foam.append((x,y,s))
            k.ell('豆香泡沫',(x,y,6.39),(s,s,.62*s),'fff6d9',seg=10,rings=6,rough=.17)
    k.validate()
    return k


def tea_egg(actors):
    """使用应用里的青花盘、茶叶蛋源贴图和落定姿态。导入后恢复棚拍的材质响应。"""
    pose=np.fromfile(actors/'acting.bin',dtype='<f4').reshape(232,93)[-1]
    # 手机 Y 朝上，glTF 导入 Blender 后 Z 朝上；手机盘直径 .944，餐具约 21 厘米。
    axis=Matrix.Rotation(radians(90),4,'X')
    plate_center=pose[57:60]
    points=[]
    objects=[]
    for name,index in (('plate',45),('egg',61)):
        bpy.ops.import_scene.gltf(filepath=str(actors/(name+'.glb')))
        obj,=[o for o in bpy.context.selected_objects if o.type=='MESH']
        model=pose[index:index+16].reshape((4,4)).T.copy()
        model[:3,3]-=plate_center
        transform=Matrix.Scale(.2222,4) @ axis @ Matrix(model) @ axis.inverted()
        obj.matrix_world=transform
        xyz=np.array([transform @ v.co for v in obj.data.vertices])
        points.append(xyz)
        obj.data.polygons.foreach_set('use_smooth',np.ones(len(obj.data.polygons),dtype=bool))
        image=next(n.image for n in obj.active_material.node_tree.nodes if n.type=='TEX_IMAGE')
        mat=bpy.data.materials.new('原片 · '+name)
        mat.use_nodes=True
        graph=mat.node_tree
        shader=graph.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=.24 if name=='plate' else .39
        shader.inputs['Coat Weight'].default_value=.18 if name=='plate' else .07
        tex=graph.nodes.new('ShaderNodeTexImage')
        tex.image=image
        if name=='egg':
            # 跟原场景的暖色卤汁分开保留透亮高光，不在底色上绘制阴影。
            brine=graph.nodes.new('ShaderNodeMixRGB')
            brine.blend_type='MULTIPLY'
            brine.inputs[0].default_value=1.
            brine.inputs[2].default_value=(1.,.79,.56,1.)
            graph.links.new(tex.outputs['Color'],brine.inputs[1])
            graph.links.new(brine.outputs[0],shader.inputs['Base Color'])
        else:
            graph.links.new(tex.outputs['Color'],shader.inputs['Base Color'])
        obj.data.materials.clear()
        obj.data.materials.append(mat)
        objects.append(obj)
    return objects,np.concatenate(points)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('native',type=Path)
    parser.add_argument('actors',type=Path)
    parser.add_argument('--samples',type=int,default=24)
    parser.add_argument('--tilt-only',action='store_true')
    parser.add_argument('--only',nargs='+',choices=SHEET)
    opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    folder=opt.out
    scene=studio.init(opt.samples)
    window,fill,rim=studio.lights(scene)
    window.data.energy=6.65
    fill.data.energy=1.32
    rim.data.color=(1.,.75,.51)
    rim.data.energy=2.35
    cam=studio.camera(scene)
    render=scene.render
    render.image_settings.file_format='PNG'
    render.image_settings.color_mode='RGBA'
    render.image_settings.color_depth='8'
    render.film_transparent=True
    render.resolution_x=640
    render.resolution_y=512
    # 环境漫射照亮瓷器下沿，实际投影由手机按离桌高度和落点计算。
    scene.world.node_tree.nodes.get('Background').inputs[1].default_value=.48
    scene.view_settings.exposure=-.24
    trays={}
    targets=opt.only or SHEET
    angles=[] if opt.tilt_only else [(37,folder),(25,folder/'low')]
    angles.extend((angle,folder/f'tilt{i}') for i,angle in sweep())
    for angle,dst in angles:
        dst.mkdir(parents=True,exist_ok=True)
        cam.rotation_euler=(-Vector((.11,-1.,hypot(1.,.11)*tan(radians(angle))))).to_track_quat('-Z','Y').to_euler()
        for slug in targets:
            path=dst/(slug+'.png')
            if path.exists():
                raise FileExistsError(path)
            if slug not in trays:
                if slug=='tea_egg':
                    trays[slug]=tea_egg(opt.actors)
                else:
                    if slug=='soy_milk':
                        recipe,k=SOY,soy_milk()
                    else:
                        recipe=next(r for r in MENU if r.slug==slug)
                        k=dish(recipe,opt.native)
                    group,points=studio.serve(scene,recipe,k)
                    trays[slug]=list(group.objects),points
            objects,points=trays[slug]
            for obj in objects:
                obj.hide_render=False
            studio.compose(cam,points,640/512,1.104)
            render.filepath=str(path)
            print('FEAST',slug,angle,len(points),flush=True)
            bpy.ops.render.render(write_still=True)
            for obj in objects:
                obj.hide_render=True


if __name__=='__main__':
    main()
