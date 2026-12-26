"""Blender 5.3：从菜单造型生成微距静帧，以及按菜名分组的整桌可编辑场景。"""
import argparse
from math import radians, cos, sin
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from recipes import MENU, dish


def init(samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=samples
    scene.cycles.max_bounces=4
    scene.cycles.diffuse_bounces=2
    scene.cycles.use_denoising=True
    scene.cycles.use_adaptive_sampling=True
    scene.cycles.adaptive_threshold=.027
    scene.cycles.seed=182
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=95
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=-.34
    scene.world=bpy.data.worlds.new('清晨 · 环境漫射')
    scene.world.use_nodes=True
    world=scene.world.node_tree.nodes.get('Background')
    world.inputs[0].default_value=(.87,.93,1.,1)
    world.inputs[1].default_value=.355
    scene.unit_settings.system='METRIC'
    scene.unit_settings.length_unit='CENTIMETERS'
    return scene


def material(name,rough,glaze=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    n=m.node_tree.nodes
    link=m.node_tree.links.new
    surface=n.get('Principled BSDF')
    surface.location=(190,50)
    n.get('Material Output').location=(520,50)
    attr=n.new("ShaderNodeAttribute")
    attr.attribute_name="Tint"
    attr.location=(-560,200)
    surface.inputs['Roughness'].default_value=rough
    surface.inputs['IOR'].default_value=1.46
    if glaze:
        link(attr.outputs['Color'],surface.inputs['Base Color'])
        surface.inputs['Coat Weight'].default_value=.16
        surface.inputs['Coat Roughness'].default_value=.21
        return m
    # 食物的颜色由造型顶点决定；微小凹凸只用于掠过表面的高光。
    tex=n.new('ShaderNodeTexCoord')
    tex.location=(-980,-180)
    fine=n.new('ShaderNodeTexNoise')
    fine.location=(-760,-150)
    fine.inputs['Scale'].default_value=880 if rough>.4 else 624
    fine.inputs['Detail'].default_value=3.4
    fine.inputs['Roughness'].default_value=.67
    link(tex.outputs['Object'],fine.inputs[0])
    bump=n.new('ShaderNodeBump')
    bump.location=(-70,-150)
    bump.inputs['Strength'].default_value=.24 if rough>.4 else .08
    bump.inputs['Distance'].default_value=.00024 if rough>.4 else .000085
    link(fine.outputs['Fac'],bump.inputs['Height'])
    link(bump.outputs['Normal'],surface.inputs['Normal'])
    mix=n.new('ShaderNodeMixRGB')
    mix.location=(-80,200)
    mix.blend_type='OVERLAY'
    mix.inputs[0].default_value=.44
    link(attr.outputs['Color'],mix.inputs[1])
    link(fine.outputs['Fac'],mix.inputs[2])
    link(mix.outputs[0],surface.inputs['Base Color'])
    return m


def linear(rgb):
    c=np.clip(np.asarray(rgb,np.float32)/255,0,1)
    return np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)


def serve(scene,recipe,k,location=(0,0,0)):
    collection=bpy.data.collections.new(recipe.name)
    scene.collection.children.link(collection)
    # 以中文部件名聚合，颗粒仍是可单独选择的连通几何。
    groups={}
    for part in k.parts:
        tag=part.name.split('·')[0].rstrip()
        group='餐瓷' if tag in ('青釉','釉碗','描金口','靛青线','青弦纹') else '餐食'
        key=(group,round(part.rough*10),part.smooth)
        groups.setdefault(key,[]).append(part)
    level=k.summary()['min'][2]
    points=[]
    for (group,bucket,smooth),parts in groups.items():
        verts,faces,colors=[],[],[]
        for part in parts:
            base=len(verts)
            verts.extend(part.verts)
            colors.extend(part.colors)
            faces.extend((a+base,b+base,c+base) for a,b,c in part.faces)
        xyz=(np.array(verts)-[0,0,level])*.01
        points.append(xyz)
        mesh=bpy.data.meshes.new(f'{recipe.name} · {group}')
        mesh.from_pydata(xyz.tolist(),[],faces)
        mesh.update()
        mesh.polygons.foreach_set('use_smooth', np.full(len(faces),smooth,dtype=bool))
        tint=mesh.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
        rgba=np.ones((len(colors),4),np.float32)
        rgba[:,:3]=linear(colors)
        tint.data.foreach_set('color',rgba.ravel())
        matname=f'{group} · {bucket:02}'
        mat=bpy.data.materials.get(matname) or material(matname,bucket*.1,group=='餐瓷')
        mesh.materials.append(mat)
        obj=bpy.data.objects.new(mesh.name,mesh)
        collection.objects.link(obj)
        obj.location=location
    return collection,np.concatenate(points)


def lights(scene):
    def area(name,source,size,color,energy):
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='DISK'
        lamp.size=size
        lamp.energy=energy
        lamp.color=color
        ob=bpy.data.objects.new(name,lamp)
        scene.collection.objects.link(ob)
        ob.location=source
        ob.rotation_euler=(Vector((0,0,.02))-ob.location).to_track_quat('-Z','Y').to_euler()
        return ob
    # 窗光从左后方切过盘沿，前侧用反光板填充。
    return [area("后窗",(-.31,.145,.46),.269,(1.,.864,.714),6.2),
            area("纸屏",(.19,-.38,.28),.48,(.78,.91,1.),1.48),
            area("窄窗",(.20,.41,.31),.16,(1.,.926,.823),1.7)]


def floor(scene):
    mesh=bpy.data.meshes.new('桌面')
    mesh.from_pydata([(-4,-4,0),(4,-4,0),(4,4,0),(-4,4,0)],[],[(0,1,2,3)])
    ground=bpy.data.objects.new('米色亚麻',mesh)
    scene.collection.objects.link(ground)
    m=bpy.data.materials.new('本色细麻')
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(.63,.55,.431,1)
    bs.inputs["Roughness"].default_value=.88
    mesh.materials.append(m)
    ground.location.z=-.000025


def camera(scene,look=(.11,-1,.78)):
    cam=bpy.data.cameras.new("造型图鉴")
    cam.type='ORTHO'
    cam.clip_start=.001
    cam.clip_end=20
    obj=bpy.data.objects.new("造型图鉴",cam)
    scene.collection.objects.link(obj)
    obj.rotation_euler=(-Vector(look)).to_track_quat('-Z','Y').to_euler()
    scene.camera=obj
    return obj


def compose(cam,points,aspect,margin):
    rotation=np.array(cam.rotation_euler.to_matrix())
    xyz=points@rotation
    center=(xyz.min(axis=0)+xyz.max(axis=0))*.5
    size=np.ptp(xyz,axis=0)
    cam.location=(center+[0,0,2.])@rotation.T
    cam.data.ortho_scale=max(size[0],size[1]*aspect)*margin


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    parser.add_argument('native',type=Path)
    parser.add_argument('--only',nargs='+',choices=[row.slug for row in MENU])
    parser.add_argument('--width',type=int,default=784)
    parser.add_argument('--samples',type=int,default=32)
    parser.add_argument('--save',action='store_true')
    parser.add_argument('--scene-only',action='store_true')
    opt=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    scene=init(opt.samples)
    floor(scene)
    lamps=lights(scene)
    cam=camera(scene)
    render=scene.render
    render.resolution_x=opt.width
    render.resolution_y=round(opt.width*.85)
    dst=opt.out/'stills'
    dst.mkdir(parents=True,exist_ok=True)
    table=[]
    for i,row in enumerate(MENU):
        if opt.only and row.slug not in opt.only:
            continue
        k=dish(row,opt.native)
        objects,pts=serve(scene,row,k)
        print('SERVE',row.slug,len(pts),len(objects.objects),flush=True)
        if not opt.scene_only:
            compose(cam,pts,render.resolution_x/render.resolution_y,1.104)
            render.filepath=str(dst/(row.slug+'.jpg'))
            bpy.ops.render.render(write_still=True)
        offset=np.array([((i%6)-2.5)*.285,(1-i//6)*.32,0.])
        table.append(pts+offset)
        for obj in objects.objects:
            obj.location=offset
        objects.hide_render=True
    if opt.save or opt.scene_only:
        for collection in scene.collection.children:
            collection.hide_render=False
        for light in lamps:
            light.location*=5.
            light.data.energy*=24
            light.data.size*=4
        render.resolution_x,render.resolution_y=3600,1800
        cam.rotation_euler=(-Vector((.02,-.65,1.))).to_track_quat('-Z','Y').to_euler()
        compose(cam,np.concatenate(table),2,1.08)
        # 打开工程即可按相机取景看全桌，实体模式用真实顶点色。
        for area in bpy.context.screen.areas:
            if area.type=='VIEW_3D':
                view=area.spaces.active
                view.region_3d.view_perspective='CAMERA'
                view.shading.type='SOLID'
                view.shading.color_type='VERTEX'
                view.overlay.show_overlays=False
        scene.render.filepath="//早市全席.jpg"
        scene.render.image_settings.quality=96
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(opt.out/'Shiyun-Breakfast.blend'),compress=True)


if __name__=="__main__":
    main()
