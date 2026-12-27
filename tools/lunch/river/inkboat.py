"""同一母型从 13 cm 一直拍到毫米级。内壁上的河图由第一次看下去的光轴投影。"""
from math import cos, sin, pi, radians
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector
from rice_spoon import surface
import tableau as tab
from motion import rig, mount, frame_point, unproject, unit, SPOON, FPS, ease, path, delivery


def topology():
    full=surface(True)
    p=full[:,:-1]
    m,n=p.shape[:2]
    # 匙尖及柄尾各收一点，闭合面共享同一圈，不在镜面留下硬接缝。
    ids=np.arange(m*n).reshape(m,n)
    ids[0]=0
    ids[-1]=(m-1)*n
    use, remap=np.unique(ids,return_inverse=True)
    grid=remap.reshape(m,n)
    points=p.reshape(-1,3)[use]
    nxt=np.roll(grid,-1,axis=1)
    faces=np.stack((grid[:-1],nxt[:-1],nxt[1:],grid[1:]),axis=-1).reshape(-1,4)
    rows=[tuple(dict.fromkeys(f)) for f in faces.tolist()]
    u,v=np.meshgrid(np.arange(n+1)/n,np.arange(m)/(m-1))
    q=np.stack((u,v),axis=-1)
    tex=np.stack((q[:-1,:-1],q[:-1,1:],q[1:,1:],q[1:,:-1]),axis=2).reshape(-1,4,2)
    keep=np.ones(faces.shape,dtype='bool')
    keep[:,1:]=faces[:,1:]!=faces[:,:-1]
    return points, rows, tex[keep]


def texture(net, name, file, channel):
    uv=net.nodes.new('ShaderNodeUVMap')
    uv.uv_map=channel
    im=net.nodes.new('ShaderNodeTexImage')
    im.name=name
    im.image=bpy.data.images.load(str(file), check_existing=True)
    im.extension='EXTEND'
    net.links.new(uv.outputs[0],im.inputs[0])
    return im.outputs['Color']


def trace_mesh(root,paint):
    pts,faces,uv=topology()
    ceramic=tab.material('青花 · 江上月','#f5f5ed',.203,coat=.43)
    spoon=tab.mesh('玲珑瓷匙',pts.tolist(),faces,ceramic,root,True)
    idx=np.empty(len(spoon.data.loops),np.int32)
    spoon.data.loops.foreach_get('vertex_index',idx)
    pp=pts[idx]
    camera=rig('A',4.30)
    local=pp+mount(4.3,SPOON)-camera.eye
    cx,cy,cz=(local@camera.basis().T).T
    ratio=camera.lens*540/36/(-cz)
    decal=np.column_stack((.5+cx*ratio/2160,.5+cy*ratio/1944))
    for field,arr in [('Band',uv),('Landscape',decal)]:
        layer=spoon.data.uv_layers.new(name=field)
        layer.data.foreach_set('uv',arr.astype('f').flatten())
    # 釉画只印在匙心，滚边、柄槽、背面单独保留。
    c=np.abs(uv[:,0]-.5)
    def soft(q):
        v=np.clip(q,0.,1.)
        return v*v*(3.-2.*v)
    # 山色在匙肩上散掉，两岸随壁弯起。只在有画的范围内发光，避免向外拉丝。
    u,v=decal[:,0]-.5,decal[:,1]-.5
    edge=(.019*np.sin(pp[:,0]*6+2.1*pp[:,1])+.013*np.sin(pp[:,0]*13-pp[:,1]*1.46))
    cover=soft((.208-c)/.055)*soft((.475-np.abs(v)+edge)/.158)
    cover*=soft((.476-np.abs(u))/.11)
    cover*=soft((.51-np.hypot(u*.82,v*.81)+edge)/.17)
    cover=np.where((np.abs(v)>=.5)|(np.abs(u)>=.5),0.,cover)
    wt=spoon.data.attributes.new('InkBorder','FLOAT','CORNER')
    wt.data.foreach_set('value',cover.astype('f'))
    net=ceramic.node_tree
    N=net.nodes.new
    L=net.links.new
    bs=net.nodes.get('Principled BSDF')
    body=texture(net,'缠枝口',paint/'pattern.png','Band')
    image=texture(net,'釉下水乡',paint/'river.png','Landscape')
    gilt=texture(net,'金线',paint/'gilding.png','Band')
    L(gilt,bs.inputs['Metallic'])
    amt=N('ShaderNodeAttribute')
    amt.attribute_name='InkBorder'
    softink=N('ShaderNodeMixRGB')
    softink.inputs[0].default_value=.98
    L(body,softink.inputs[1])
    L(image,softink.inputs[2])
    paintmix=N('ShaderNodeMixRGB')
    L(amt.outputs['Fac'],paintmix.inputs[0])
    L(body,paintmix.inputs[1])
    L(softink.outputs[0],paintmix.inputs[2])
    L(paintmix.outputs[0],bs.inputs[0])
    shine=N('ShaderNodeEmission')
    L(paintmix.outputs[0],shine.inputs['Color'])
    shine.inputs['Strength'].default_value=.95
    rising=N('ShaderNodeMixShader')
    L(shine.outputs[0],rising.inputs[1])
    L(bs.outputs[0],rising.inputs[2])
    L(rising.outputs[0],net.nodes.get('Material Output').inputs['Surface'])
    return spoon,rising.inputs[0]


def blade():
    """一瓣桂花似舟，暖金内脉，反面透光；带一点纵向弧度。"""
    amber=tab.material('桂影','#f8ab14',.34,coat=.2)
    net=amber.node_tree
    N=net.nodes.new
    L=net.links.new
    mat=net.nodes.get('Principled BSDF')
    a=N('ShaderNodeVertexColor')
    a.layer_name='金脉'
    L(a.outputs['Color'],mat.inputs['Base Color'])
    L(a.outputs['Color'],mat.inputs['Emission Color'])
    mat.inputs['Emission Strength'].default_value=.21
    mat.inputs['Subsurface Weight'].default_value=.017
    mat.inputs['Subsurface Scale'].default_value=.034
    v=[]; f=[]; color=[]
    nx,ny=48,16
    for i in range(nx+1):
        x=i/nx*2-1
        for j in range(ny+1):
            y=j/ny*2-1
            width=.254*max(0,1.-x*x)**.65*(1+.31*x)+.0007
            z=.095*x*x+.066*abs(y)**1.73+.041*x*y+.007*cos(y*16+x*2)
            v.append((x*.5,y*width+.045*x*x,z))
            k=(.13+.53*abs(y)**2+.56*np.exp(-(y*16)**2)+.21*x
               +.08*cos(26*y+x*6)+.18*abs(x)**3)
            color.append((.99,min(.78,.128+.46*k),.002+.031*k*k,1.))
            if i<nx and j<ny:
                q=i*(ny+1)+j
                f.append((q,q+ny+1,q+ny+2,q+1))
    ob=tab.mesh('金桂 · 叶舟',v,f,amber,None,True)
    layer=ob.data.color_attributes.new(name='金脉',type='FLOAT_COLOR',domain='POINT')
    layer.data.foreach_set('color',np.asarray(color,dtype='f').flatten())
    mod=ob.modifiers.new('叶缘','SOLIDIFY')
    mod.thickness=.011
    mod.offset=0.
    ob.rotation_mode='QUATERNION'
    return ob


# t、投影中心、投影长度、盘旋角、展面。用定长 12 mm 的叶片反求离镜深度。
# 临窗时从碗口上方盘过，在窗棂、月洞、汤面三层之间交接视线。
_DRIFT=np.array([
    (4.24,350,723,80, 11,.75),
    (4.32,367,739,84, 6,.74),
    (4.54,302,620,94, 37,.80),
    (4.91,173,539,93, 66,.79),
    (5.12,219,596,76, 136,.52),
    (5.30,299,554,63, 160,.64),
    (5.47,283,478,52, 194,.76),
    (5.68,206,515,46, 227,.85),
    (5.86,163,629,39, 269,.69),
    (6.03,181,670,35, 300,.73),
    (6.15,166,721,35, 336,.67),
    (6.44,126,811,34, 365,.88),
])
_DOCK=np.array([
    (4.30,.303,-.474,.363,.301,7.,1.,3.),
    (4.42,.268,-.406,.362,.515,8.,1.,2.),
    (4.65,.139,-.271,.362,.815,11.,1.,2.),
    (4.85,.01,-.15,.365,1.08,11.,1.,1.),
    (5.06,-.12,-.10,.372,1.21,7.,1.,-2.),
    (5.32,-.085,-.102,.368,1.20,12.,2.,3.),
    (6.29,-.08,-.15,.37,1.2,10.,1.,2.),
    (6.61,-.15,-.24,.376,1.21,13.,1.,3.),
    (6.86,-.28,-.55,.387,1.21,22.,3.,4.),
    (6.98,-.19,-.42,.39,1.21,17.,4.,1.),
    (7.21,-.21,-.48,.378,1.21,15.,1.,1.),
])


def pose(t,shot):
    x,y,z,length,a,tip,tilt=path(t,_DOCK)
    loc=mount(t, SPOON+[x,y,z])
    angle=delivery(t)[1]+radians(a)
    rot=(Matrix.Rotation(angle,3,'Z')@Matrix.Rotation(radians(tip),3,'Y')
         @Matrix.Rotation(radians(tilt),3,'X')).to_quaternion()
    if shot=='A' and t<5.40:
        # 画中舟从釉下浮出时，摄影机已在撤离。守住银幕长轴，不能像突然起飞。
        eye=rig('A',t)
        depth=-(eye.basis()[2]@(loc-eye.eye))
        width=83.5-19.4*ease(t,4.30,5.28)
        length=min(length,width*depth/(15*eye.lens))
    if shot=='B':
        if t<6.39:
            cx,cy,pix,roll,spin=path(t,_DRIFT)
            camera=rig(shot,t)
            if t<6.29:
                length=1.20
            d=length*camera.lens*540/(36*pix)
            lift=1-ease(t,5.78,6.39)
            start=unproject(camera,(cx,cy),d)
            loc=loc+(start-loc)*lift
            loc[2]+=.74*sin(lift*pi)
            view=Matrix(camera.basis()).transposed()
            air=(view@Matrix.Rotation(radians(roll),3,'Z')@
                 Matrix.Rotation(np.arccos(spin),3,'X')).to_quaternion()
            rot=rot.slerp(air,float(lift))
    return loc,rot,float(length)


def dimensions(shot,t,size):
    # 薄薄一线描金随匙腹曲率展开，叶尖始终贴着瓷面。
    relief=.55+.45*ease(t,4.32,5.18) if shot=='A' else 1.
    return size,size*relief,size*relief


class Boat:
    def __init__(self,root,paint):
        self.spoon,self.wet=trace_mesh(root,paint)
        self.leaf=blade()

    def animate(self,i,shot):
        t=i/FPS
        self.wet.default_value=ease(t,4.301,4.592) if shot=='A' else 1.
        self.wet.keyframe_insert('default_value',frame=i)
        xyz,rotation,size=pose(t,shot)
        obj=self.leaf
        # 让快门两端取到连续的轨迹，出画前只隐藏可见性。
        obj.hide_render=shot=='B' and i<258
        obj.keyframe_insert('hide_render',frame=i-.5)
        if obj.rotation_quaternion.dot(rotation)<0:
            rotation.negate()
        obj.location=xyz
        obj.rotation_quaternion=rotation
        obj.scale=dimensions(shot,t,size)
        for channel in ('location','rotation_quaternion','scale'):
            obj.keyframe_insert(channel,frame=i)


def build(root,paint):
    return Boat(root,Path(paint))
