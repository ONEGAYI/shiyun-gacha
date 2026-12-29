"""在原生部件上整形、挂色，供官方食器和离线图录共用；原片仍用 DishMesh。"""
from itertools import groupby
from math import atan2, cos, hypot, sin
from pathlib import Path
from random import Random
import struct


CM = 22.22  # 原片 0.9 场景单位约为 20 厘米。


def _native(root, filename):
    data=(Path(root)/(filename+".bin")).read_bytes()
    magic,n,indices=struct.unpack_from(">4sII",data)
    if magic!=b"SY01" or indices%3 or len(data)!=12+n*16+indices*2:
        raise ValueError(filename+"：请重新导出手机网格")
    points=list(struct.iter_unpack(">4f",data[12:12+n*16]))
    faces=list(struct.iter_unpack(">HHH",data[12+n*16:]))
    return points,faces


def _serve(k, label, shade, rough, points, faces):
    # 旋转 +90° 绕 X，把 Y 朝上转成 Z 朝上。
    vertices=[]
    colors={}
    for x,y,z,ao in points:
        v=(x*CM,-z*CM,y*CM)
        colors[v]=shade(x,y,z,ao)
        vertices.append(v)
    k.mesh(label,vertices,faces,lambda *v:colors[v],rough=rough)


def _ease(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)


def _pleat(points, press, twist, seam):
    # 原生经线已有长短褶，末端极点是偏离包底中心的收口。把捏口局部坐标
    # 转到手指方向，鼓出饱满的包肩；指腹经过处褶子较浅，指尖折向一边。
    cx,_,cz,_=points[-1]
    for x,y,z,ao in points:
        shoulder=_ease((y-.082)/.14)
        if shoulder:
            r=hypot(x-cx,z-cz)
            a=atan2(z-cz,x-cx)-seam
            pinch=1-_ease((r-.009)/.05)
            ridge=.5+.27*sin(4*a)+.22*cos(7*a+1.)
            angle=a+shoulder*(twist+.065*sin(3*a)+.03*cos(5*a))-.17*pinch
            # 最后一褶搭在旁边几褶的根上，留一个不规则的小面结。
            flap=(.5+.5*cos(angle))**2*_ease(r/.017)*pinch
            size=r*(1+shoulder*(.1+.018*cos(2*a)))
            u=size*cos(angle)+.01*pinch
            v=size*sin(angle)*(1-.39*pinch)
            x=cx+u*cos(seam)-v*sin(seam)
            z=cz+u*sin(seam)+v*cos(seam)
            y-=press*_ease((y-.082)/.17)*(1-.25*_ease((r-.065)/.08))
            y+=.009*pinch+.014*flap+.016*_ease((.021-r)/.02)
            y+=shoulder*(1-pinch)*(.007*sin(3*a)+.012*ridge*ao)
            ao*=1-.42*ridge*(1-pinch)-.54*pinch
        yield x,y,z,ao


def buns(k,native):
    # 与手机内实际承托脚面的碟底高度一致，口缘延续图录的靛青釉。
    inner=[(.45,.066),(.436,.058),(.404,.044),(.358,.027),(.30,.013),
           (.254,.006),(.204,.002),(.144,0),(0,0)]
    profile=[(0,-.58),(3.6,-.58),(3.65,-1.1),(4.05,-1.1),(4.26,-.51),
             (5.2,-.4),(6.75,-.15),(7.9,.1),(9.4,.8),(10.18,1.32),(10.2,1.47),(10.1,1.52)]
    k.lathe("青釉 · 碟",profile+[(r*CM,y*CM) for r,y in inner],"e2e9de",rough=.235)
    k.lathe("描金口",[(10.15,1.51),(10.05,1.53)],"ba8852",rough=.28)
    k.lathe("靛青线",[(9.81,1.38),(9.65,1.31)],"365f78",rough=.27)

    def roll_foot(points):
        # 落桌时的水平余动可达 1.75% 盘径。只把外缘卷上去，内掌仍贴碟。
        slide=.0175*(2*max(r for r,_ in profile))/CM
        for x,y,z,ao in points:
            if y<.05:
                r=hypot(x,z)+slide
                for (b,hb),(a,ha) in zip(inner,inner[1:]):
                    if r>=a:
                        y=max(y,ha+(hb-ha)*(r-a)/(b-a))
                        break
            yield x,y,z,ao

    def dough(x,y,z,ao):
        mottling=.08*sin(284*x-415*z+61*y)*cos(128*x+69*y)+.055*sin(63*x-22*z+38*y)
        base=k.mix("ecd7b9","fffaf1",.43+2.2*y+mottling)
        return k.mix(base,"a15e34",.57*ao)

    # 前只顺势收口，左后那只按得扁，右后那只竖起一小撮面。
    for i,grip in enumerate(((.046,.23,-.5),(.058,.35,2.3),(.033,.42,1.1))):
        points,faces=_native(native,"bun"+str(i))
        _serve(k,"鲜肉包"+str(i+1),dough,.59,roll_foot(_pleat(points,*grip)),faces)


def _crumbs(points):
    # DishMesh.mince 把每条肉丝从一个断头扫到另一头，两端都是一圈重合极点。
    # 依这两个端点分段，兼容长肉丝和截面数不同的短茬。
    piece=[]
    for _,group in groupby(points):
        row=list(group)
        if piece and len(row)>1:
            yield piece+row
            piece=[]
        else:
            piece.extend(row)
    if piece:
        raise ValueError("肉末：原生断面缺少端点")


def _mince(points,faces):
    rng=Random(721)
    pieces,shreds,offcuts=[],[],{}
    for piece in _crumbs(points):
        x0,_,z0,_=piece[0]
        x1,_,z1,_=piece[-1]
        span=hypot(x1-x0,z1-z0)
        dx,dz=(x1-x0)/span,(z1-z0)/span
        cx,cz=(x0+x1)*.5,(z0+z1)*.5
        # 摊开中间几撮肉，越往外越收住，留一圈干净的蛋面。
        spread=1.59-.37*_ease((hypot(cx,cz)-.09)/.09)
        px,pz=cx*spread+.14*cz,cz*spread*.93
        # 沿原来的断面剁短、压宽，减掉一部分回卷，保留撕裂的凹口。
        length=span*(.78-.33*_ease((span-.015)/.025))*rng.uniform(.85,1.16)
        width=rng.uniform(.94,1.56)
        rise=rng.uniform(.9,1.43)
        lean=rng.uniform(-.44,.44)
        local=[]
        for x,y,z,ao in piece:
            u=2*((x-cx)*dx+(z-cz)*dz)/span
            v=(z-cz)*dx-(x-cx)*dz
            local.append((u,v,y,ao))
        # 原生肉丝的弯度按 1-u² 分布，从各断面的侧向偏移估计回卷量。
        bend=sum(v for _,v,_,_ in local)/sum(1-u*u for u,_,_,_ in local)
        # 较大的肉块沿撕口剁下一绺，横斜贴在旁边，仍共用原来的断面与活动分组。
        side=1 if lean>0 else -1
        angle=side*(.45+abs(lean)*2.)
        sx,sz=cos(angle)*dx-sin(angle)*dz,sin(angle)*dx+cos(angle)*dz
        for u,v,y,ao in local:
            across=width*(v-.55*bend*(1-u*u))*(1-lean*u+.11*sin(325*y+410*v))
            h=y*rise*(1+.58*lean*u+.058*cos(524*v+297*px)) if y>0 else y
            if span>.024:
                offcuts[len(pieces)]=len(points)+len(shreds)
                x=px-.015*side*dz+.64*length*u*sx-.58*across*sz
                z=pz+.015*side*dx+.64*length*u*sz+.58*across*sx
                shreds.append((x,h*.63,z,.78*ao+.046))
            across+=.16*side*h
            pieces.append((px+length*u*dx-across*dz,h,pz+length*u*dz+across*dx,ao))
    cuts=[tuple(offcuts[i] for i in tri) for tri in faces if tri[0] in offcuts]
    return pieces+shreds,faces+cuts


def _pool(a):
    # 酱汁从肉末底下铺开，顺着两边的空隙淌出短舌。
    return (.192+.015*cos(2*a+.15)+.011*sin(7*a)-.007*cos(4*a+.2)+.009*sin(a)
            +.007*cos(11*a+.6)+.004*sin(22*a)+.011*max(0,cos(a-2.93))**25
            +.018*max(0,cos(a-1.26))**32)


def _surface(points):
    # 保留碗边弯月面，把原生蛋面上的三圈采样收拢到酱汁薄边，不另盖一层网格。
    half=.002
    depth=.00205
    for x,y,z,ao in points:
        r=hypot(x,z)
        if 0<r<.342:
            rim=_pool(atan2(z,x))
            if r<.18:
                q=r*(rim-half)/.18
            elif r<.216:
                q=rim+(r-.198)*half/.018
            else:
                q=.342-(.342-rim-half)*(.342-r)/(.342-.216)
            x,z=x*q/r,z*q/r
            y+=depth*_ease((rim+half-q)/(2*half))
        elif not r:
            y+=depth
        yield x,y,z,ao


def custard(k,native):
    def glaze(x,y,z,ao):
        if .049<y<=.054:
            return "b38751"
        if .031<y<=.035 or .018<y<=.026:
            return "255375"
        return k.mix("accfc9","edf1df",.65+1.4*y)

    def egg(x,y,z,ao):
        edge=hypot(x,z)-_pool(atan2(z,x))
        yellow=k.mix("ffdb69","fff39d",.51-.84*x+.058*sin(103*x-57*z))
        oil=.055*sin(96*x+115*z)*cos(93*x-81*z)
        broth=k.mix("5c200b","df8627",.12+oil+.78*_ease((edge+.022)/.027))
        return k.mix(yellow,broth,_ease((.002-edge)/.003))

    def pork(x,y,z,ao):
        variation=.21*sin(357*x+193*z)+.18*cos(490*y-357*z)
        lean=k.mix("63210e","e79146",1.22-1.75*ao+variation)
        fat=max((.11-ao)/.04,.65*_ease((variation-.18)/.15)*_ease((.39-ao)/.2))
        return k.mix(lean,"f8cf8b",fat)

    _serve(k,'釉碗',glaze,.21,*_native(native,'bowl'))
    points,faces=_native(native,'egg')
    _serve(k,'蒸蛋',egg,.16,_surface(points),faces)
    points,faces=_native(native,'mince')
    _serve(k,'肉末',pork,.335,*_mince(points,faces))
