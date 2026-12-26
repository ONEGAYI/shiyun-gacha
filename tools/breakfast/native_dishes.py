"""把 Android 造型变换到厘米制桌面，给离线展示准备不随镜头变化的底色。"""
import math
from pathlib import Path
import struct


def add(k, root, filename, label, shade, rough):
    data=(Path(root)/(filename+".bin")).read_bytes()
    magic,n,indices=struct.unpack_from(">4sII",data)
    if magic!=b"SY01" or indices%3 or len(data)!=12+n*16+indices*2:
        raise ValueError(filename+"：请重新导出手机网格")
    # 旋转 +90° 绕 X，把 Y 朝上转成 Z 朝上；约 0.9 场景单位对应直径 20 厘米。
    vertices=[]
    colors={}
    for x,y,z,ao in struct.iter_unpack(">4f",data[12:12+n*16]):
        v=(x*22.22,-z*22.22,y*22.22)
        colors[v]=shade(x,y,z,ao)
        vertices.append(v)
    faces=struct.iter_unpack(">HHH",data[12+n*16:])
    k.mesh(label,vertices,faces,lambda *v:colors[v],rough=rough)


def buns(k,native):
    # 与手机内实际承托脚面的碟底高度一致，口缘延续图录的靛青釉。
    inner=[(.45,.066),(.436,.058),(.404,.044),(.358,.027),(.30,.013),
           (.254,.006),(.204,.002),(.144,0),(0,0)]
    profile=[(0,-.58),(3.6,-.58),(3.65,-1.1),(4.05,-1.1),(4.26,-.51),
             (5.2,-.4),(6.75,-.15),(7.9,.1),(9.4,.8),(10.18,1.32),(10.2,1.47),(10.1,1.52)]
    k.lathe("青釉 · 碟",profile+[(r*22.22,y*22.22) for r,y in inner],"e2e9de",rough=.235)
    k.lathe("描金口",[(10.15,1.51),(10.05,1.53)],"ba8852",rough=.28)
    k.lathe("靛青线",[(9.81,1.38),(9.65,1.31)],"365f78",rough=.27)
    def dough(x,y,z,ao):
        base=k.mix("f7ddb0","fff3dc",.29+2.5*y+.061*math.sin(284*x-415*z))
        return k.mix(base,"975b31",.58*ao)
    for i in range(3):
        add(k,native,"bun"+str(i),"鲜肉包"+str(i+1),dough,.63)


def custard(k,native):
    def glaze(x,y,z,ao):
        if .049<y<=.054:
            return "b38751"
        if .031<y<=.035 or .018<y<=.026:
            return "255375"
        return k.mix("accfc9","edf1df",.65+1.4*y)
    def egg(x,y,z,ao):
        # 和 special.mat 的静置酱汁用同一片主池、左侧细流和前端小支流。
        u=x+.011*math.sin(44*z)+.005*math.cos(102*x+56*z)
        v=z+.011*math.cos(36*x)+.13*u+.005*math.sin(88*z-65*x)
        pool=math.hypot(.83*u,1.14*v)-.148
        left=math.hypot(.27*(u+.128),v+.018+.36*(u+.128))-.028
        front=math.hypot(u-.099+.31*(v-.062),.35*(v-.062))-.031
        edge=min(pool,left,front)+.003*math.cos(122*z+67*x)
        t=max(0,min(1,(.010-edge)/.023))
        stain=t*t*(3-2*t)
        yellow=k.mix("ffbd17","ffde50",.48-.94*x+.07*math.sin(103*x-57*z))
        broth=k.mix("e48224","9e3e11",(.006-edge)/.065)
        return k.mix(k.mix(yellow,broth,stain),"62250b",.19*ao)
    def pork(x,y,z,ao):
        variation=.11*math.sin(217*x+133*z)+.09*math.cos(430*y-357*z)
        lean=k.mix("692a12","c56d30",1.-1.83*ao+variation)
        return k.mix(lean,"edaf70",(.11-ao)/.04)
    add(k,native,'bowl','釉碗',glaze,.21)
    add(k,native,'egg','蒸蛋',egg,.18)
    add(k,native,'mince','肉末',pork,.51)
