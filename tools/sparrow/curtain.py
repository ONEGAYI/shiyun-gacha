"""窗纱与系带。按弧长的形态键保存在源场景，风从室内向镜头传播。"""
from math import sin, cos, pi, radians
import bpy
from mathutils import Vector
from motion import step, streamer, FPS


def linen(name, tint):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color=(*tint,1)
    mat.use_nodes = True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=mat.diffuse_color
    bs.inputs['Roughness'].default_value=.86
    bs.inputs['Sheen Weight'].default_value=.32
    return mat


def fabric(name, rows, cols, sample, materials, band):
    faces=[]
    for j in range(rows):
        for i in range(cols):
            a=j*(cols+1)+i
            faces.append((a,a+1,a+cols+2,a+cols+1))
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(list(sample(0)),[],faces)
    obj=bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    for m in materials:
        mesh.materials.append(m)
    for poly in mesh.polygons:
        poly.use_smooth=True
        poly.material_index=int(band(*divmod(poly.index,cols)))
    obj.shape_key_add(name='无风')
    keys=mesh.shape_keys
    keys.use_relative=False
    keys.key_blocks[0].interpolation='KEY_LINEAR'
    for n,frame in enumerate(range(139,242,2),1):
        key=obj.shape_key_add(name='风 %03d'%frame,from_mix=False)
        key.interpolation='KEY_LINEAR'
        key.data.foreach_set('co',[x for v in sample(frame/FPS) for x in v])
        keys.eval_time=key.frame
        keys.keyframe_insert('eval_time',frame=frame+1)
    return obj


def gauze(t):
    # 帘头在室内。帘褶从上到下随风掀起，窗口张到足够宽后才越过窗平面。
    for j in range(37):
        u=j/36
        swell=step(t,4.80+.06*u,5.21+.09*u)
        gust=step(t,5.39+.18*u,6.06+.24*u)
        after=step(t,6.38,7.86)
        lift=gust*(1-.69*after)
        for i in range(41):
            v=i/40
            fold=sin(9*pi*v+.6*sin(6*u-3*t)*swell)
            billow=lift*u*u*(1+.1*sin(13*u-8*t+v))
            x=-21+v*(20-11*sin(pi*u)**2-6*u+4*swell*sin(pi*u))+billow*(15+7*v)
            y=7+1.18*fold-3.7*swell*sin(u*pi)-37*billow
            z=82-74*u+u*u*(.53*fold+billow*(19+9*v))
            yield x,y,z


def silk(t):
    points=streamer(t)
    for j,xyz in enumerate(points):
        p=Vector(xyz)
        axis=Vector(points[min(j+1,56)])-Vector(points[max(j-1,0)])
        axis.normalize()
        a=Vector((1,0,0))
        edge=(a-axis.dot(a)*axis).normalized()
        twist=.34*sin(.21*j-7*t)*step(t,5,5.75)+.13*cos(j*.22)
        edge=edge*cos(twist)+axis.cross(edge)*sin(twist)
        normal=axis.cross(edge)
        for i in range(13):
            w=i/6-1
            width=1.1+2.95*step(j,0,24)
            yield p+edge*(width*w)+normal*(.33*w*w+.17*sin(5*w+j*.3))+axis*(w*step(j,51,56))


def build():
    trim=linen('滚边 · 石墨',(.23,.21,.19))
    cloth=linen('棉纱 · 象牙',(.81,.79,.74))
    ribbon=linen('束带 · 缎',(.63,.59,.53))
    fabric('向外鼓起的帘',36,40,gauze,(cloth,trim),lambda r,c:r==34 or c==38)
    fabric('镜前的带尾',56,12,silk,(ribbon,trim),lambda r,c:c in (0,11) or r==54)
