"""服务员把一整盘推过河畔餐桌。所有食器固定于托盘局部坐标。"""
import bpy
import math
from math import sin, cos, pi, radians
from mathutils import Vector
from motion import DISH, SPOON, delivery


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    s.unit_settings.system='METRIC'
    s.unit_settings.scale_length=.01
    s.render.fps=60
    s.render.fps_base=1


def rgb(css):
    v=bytes.fromhex(css.lstrip('#'))
    return tuple((c/255/12.92 if c<=10 else ((c/255+.055)/1.055)**2.4) for c in v)+(1.,)


def material(name, color, rough=.38, metal=0., coat=0.):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    b=m.node_tree.nodes.get('Principled BSDF')
    for k,v in (('Base Color',rgb(color)),('Roughness',rough),('Metallic',metal),
                ('Coat Weight',coat),('Coat Roughness',.115)):
        b.inputs[k].default_value=v
    m.diffuse_color=rgb(color)
    return m


def grain(name, a, b, axis, rough=.35):
    m=material(name,a,rough,coat=.27)
    tr=m.node_tree
    N=tr.nodes.new
    L=tr.links.new
    p=tr.nodes.get('Principled BSDF')
    v=N('ShaderNodeVectorMath')
    v.operation='MULTIPLY'
    L(N('ShaderNodeTexCoord').outputs['Object'], v.inputs[0])
    v.inputs[1].default_value=axis
    n=N('ShaderNodeTexNoise')
    L(v.outputs[0],n.inputs[0])
    for k,x in (('Scale',1.12),('Detail',5.2),('Roughness',.64),('Distortion',.42)):
        n.inputs[k].default_value=x
    c=N('ShaderNodeValToRGB')
    r=c.color_ramp
    r.elements[0].position=.26
    r.elements[1].position=.75
    r.elements[0].color=rgb(a)
    r.elements[1].color=rgb(b)
    L(n.outputs['Fac'],c.inputs[0])
    L(c.outputs[0],p.inputs[0])
    bump=N('ShaderNodeBump')
    bump.inputs['Strength'].default_value=.22
    bump.inputs['Distance'].default_value=.014
    L(n.outputs['Fac'],bump.inputs['Height'])
    L(bump.outputs['Normal'],p.inputs['Normal'])
    return m


def empty(name,parent=None,loc=(0,0,0)):
    obj=bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(obj)
    obj.parent=parent
    obj.location=loc
    obj.empty_display_size=.8
    return obj


def mesh(name,v,f,mat=None,parent=None,smooth=False):
    data=bpy.data.meshes.new(name)
    data.from_pydata(v,[],f)
    data.update()
    obj=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    obj.parent=parent
    if mat:
        data.materials.append(mat)
    if smooth:
        data.polygons.foreach_set('use_smooth',[True]*len(f))
    return obj


def bevel(obj, width, seg=3):
    m=obj.modifiers.new('手工磨边','BEVEL')
    m.width=width
    m.segments=seg
    m.harden_normals=True
    obj.modifiers.new('平面保光','WEIGHTED_NORMAL')
    return obj


def box(name,loc,dim,mat,r=0,parent=None):
    x,y,z=[v*.5 for v in dim]
    v=[(i*x,j*y,k*z) for k in (-1,1) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))]
    f=[(3,2,1,0),(4,5,6,7)]+[(i,(i+1)%4,(i+1)%4+4,i+4) for i in range(4)]
    obj=mesh(name,v,f,mat,parent)
    obj.location=loc
    return bevel(obj,r) if r else obj


def frame(name,p,loop,mat,*,cap=False,rounding=0.):
    """矩形车边。四角为真圆弧，剖面同时生成木口外壁、上沿与内壁。"""
    v=[]
    f=[]
    n=11
    for i,(x,y,r,z) in enumerate(loop):
        for k,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
            for j in range(n):
                a=(k+j/(n-1))*pi*.5
                v.append((sx*(x-r)+r*cos(a),sy*(y-r)+r*sin(a),z))
    length=n*4
    for i in range(len(loop)-int(cap)):
        j=(i+1)%len(loop)
        for k in range(length):
            a,b=k,(k+1)%length
            f.append((i*length+a,i*length+b,j*length+b,j*length+a))
    if cap:
        f.append(tuple(reversed(range(length))))
        f.append(tuple(range(len(v)-length,len(v))))
    obj=mesh(name,v,f,mat,p)
    if rounding:bevel(obj,rounding,3)
    return obj


def rod(name,parent,profile,mat,loc,tilt,yaw):
    n=32
    verts=[]
    for y,r in profile:
        verts.extend([(r*cos(i*pi*2/n),y,-r*sin(i*pi*2/n)) for i in range(n)])
    faces=[]
    for k in range(len(profile)-1):
        for i in range(n):
            a,b=i,(i+1)%n
            faces.append((k*n+a,k*n+b,(k+1)*n+b,(k+1)*n+a))
    faces.extend([tuple(reversed(range(n))),tuple(range(len(verts)-n,len(verts)))])
    ob=mesh(name,verts,faces,mat,parent,True)
    ob.location=loc
    ob.rotation_euler=(tilt,0,yaw)
    return ob


def lay_sticks(tray,brass):
    # 细端落瓷枕，粗端搁在漆盘上。向上翘起一度半。
    rest=material('青瓷筷枕','#96bab0',.20,coat=.45)
    sticks=grain('乌木筷','#29100e','#813823',(.95,.18,3.7),.28)
    jade=material('筷头乌漆','#250f0c',.25,coat=.45)
    box('Chopstick pillow',(10.93,6.95,1.635),(3.52,1.26,.79),rest,.235,tray)
    for x in (9.41,12.45):
        box('Pillow · raised end',(x,6.95,1.997),(.55,1.29,.62),rest,.24,tray)
    for i in (-1,1):
        base=(10.80+i*.66,-.84,1.928)
        tilt=radians(1.985)
        yaw=radians(-1.15+i*.50)
        rod('Chopsticks',tray,[(-10.95,.285),(-10.78,.292),(-7.,.29),
             (4.,.224),(10.68,.157),(10.79,.143),(10.84,.11)],sticks,base,tilt,yaw)
        rod('Cap',tray,[(-11.21,.155),(-11.15,.27),(-11.03,.3),(-8.32,.301)],jade,base,tilt,yaw)
        for y,r in ((-11.01,.11),(-8.89,.045),(-8.68,.14),(-8.31,.057)):
            rod('Fine brass',tray,[(y,.304),(y+r,.304)],brass,base,tilt,yaw)


def table():
    lacquer=grain('松石漆 · 横向流纹','#153436','#407070',(.027,.39,1.55),.245)
    brass=material('斑金','#e2aa56',.28,.82)
    timber=grain('老榆木','#391e14','#7a4325',(.045,.56,1.25),.35)
    traywood=grain('红漆盘','#38100c','#87331a',(.068,.81,1.8),.283)
    inset=grain('髹漆盘心','#321d16','#6e3520',(.07,.51,1.8),.34)
    box('TeaTable',(0,0,-2.),(144.,78.,4.),lacquer,.60)
    frame('桌围',None,[(72.76,39.76,3.,-4.4),(72.76,39.76,3.,.13),
                       (71.,38.,2.6,.13),(71.,38.,2.6,-4.4)],timber,rounding=.10)
    for offset in (1.95,2.21):
        frame('压线',None,[(72-offset,39-offset,2.4,-.04),(72-offset,39-offset,2.4,.01),
             (71.95-offset,38.95-offset,2.35,.01),(71.95-offset,38.95-offset,2.35,-.04)],brass)
    box('围板',(0,0,-7.5),(132,68,7.2),timber,.32)
    for x in (-62,62):
        for y in (-30,30):
            box('桌脚',(x,y,-40),(6,6,72),timber,.46)
            box('脚箍',(x,y,-69),(6.14,6.14,1.4),brass,.075)

    tray=empty('Service')
    frame('Tray',tray,[(16.74,12.55,1.57,0.),(17.53,13.34,2.,.58),
          (18.35,14.16,2.42,2.14),(18.36,14.17,2.42,2.37),
          (17.94,13.75,2.19,2.37),(17.18,12.99,1.98,1.16)],
          traywood,cap=True,rounding=.068)
    frame('Tray centre',tray,[(17.16,12.96,1.95,1.145),(17.16,12.96,1.95,1.24)],inset,cap=True)
    for x,y,r,z,d in ((18.25,14.06,2.33,2.384,.088),(16.94,12.75,1.79,1.252,.04)):
        frame('回纹边',tray,[(x,y,r,z-.045),(x,y,r,z),(x-d,y-d,r-d,z),(x-d,y-d,r-d,z-.045)],brass)
    lay_sticks(tray,brass)
    empty('Vessel',tray,DISH)
    empty('Boat',tray,SPOON)
    return tray


def set_tray(p,t):
    loc,angle=delivery(t)
    p.location=loc
    p.rotation_euler.z=angle


def area(name, loc, aim, color, power, length, width):
    data=bpy.data.lights.new(name,'AREA')
    data.shape='RECTANGLE'
    data.size=length
    data.size_y=width
    data.color=color
    data.energy=power
    ob=bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(ob)
    ob.location=loc
    ob.rotation_euler=(Vector(aim)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    return ob


def daylight(study=False):
    scene=bpy.context.scene
    world=bpy.data.worlds.new('午后晴空')
    world.use_nodes=True
    scene.world=world
    n=world.node_tree.nodes
    link=world.node_tree.links.new
    bg=n.get('Background')
    bg.inputs['Color'].default_value=(.53,.735,1.,1.)
    bg.inputs['Strength'].default_value=.52
    if not study:
        # 同一片正午天光既负责屋外空气透视，也要出现在漆面和河水的倒影里。
        view=n.new('ShaderNodeTexCoord').outputs['Generated']
        sep=n.new('ShaderNodeSeparateXYZ')
        link(view,sep.inputs[0])
        height=n.new('ShaderNodeMath')
        height.operation='ABSOLUTE'
        link(sep.outputs['Z'],height.inputs[0])
        sky=n.new('ShaderNodeValToRGB')
        sky.color_ramp.elements[0].color=(1.32,1.51,1.63,1.)
        sky.color_ramp.elements[1].color=(.076,.35,.84,1.)
        sky.color_ramp.elements[1].position=.74
        link(height.outputs[0],sky.inputs[0])
        cloud=n.new('ShaderNodeTexNoise')
        cloud.inputs['Scale'].default_value=4.05
        cloud.inputs['Detail'].default_value=8
        cloud.inputs['Roughness'].default_value=.69
        vec=n.new('ShaderNodeVectorMath')
        vec.operation='MULTIPLY'
        link(view,vec.inputs[0])
        vec.inputs[1].default_value=(.93,1.,2.3)
        link(vec.outputs[0],cloud.inputs[0])
        cirrus=n.new('ShaderNodeValToRGB')
        cirrus.color_ramp.elements[0].position=.495
        cirrus.color_ramp.elements[1].position=.67
        link(cloud.outputs['Fac'],cirrus.inputs[0])
        brighten=n.new('ShaderNodeMixRGB')
        link(cirrus.outputs[0],brighten.inputs[0])
        link(sky.outputs[0],brighten.inputs[1])
        brighten.inputs[2].default_value=(2.4,2.31,2.26,1.)
        link(brighten.outputs[0],bg.inputs[0])
        bg.inputs['Strength'].default_value=.85
        area('天井透光',(2,89,115),(0,199,26),(1.,.83,.63),75200,192,85)
        area('蓝天反射',(-72,-118,73),(-12,175,71),(.7,.84,1.),102000,110,145)
        sun=bpy.data.lights.new('午阳','SUN')
        sun.energy=3.22
        sun.angle=radians(2.72)
        sun.color=(1.,.828,.60)
        obj=bpy.data.objects.new('午阳',sun)
        bpy.context.collection.objects.link(obj)
        obj.rotation_euler=Vector((.50,.78,-.58)).to_track_quat('-Z','Y').to_euler()
    area('明窗',(-54,-53,83),(3,0,0),(1.,.88,.73),9450 if not study else 26800,65,82)
    area('门楣光',(64,32,73),(0,0,5),(.74,.88,1.),15500 if not study else 21000,31,74)
    area('餐位柔光',(-5,54,51),(0,0,2),(1.,.81,.63),8700,49,10)
