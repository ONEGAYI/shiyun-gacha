"""桌后是实景木窗与纸山。灯位不跟相机移动，封印、掀盖和拍桌各有一次明暗呼吸。"""
from math import cos, pi, sin
from random import Random

import bpy
from mathutils import Vector

from tools.fold.clay import Carving, material, turn, block
from tools.fold.score import bed, moon, pulse, ramp


def table(material=material):
    dark = material('桌牙', (.074,.069,.062), .55)
    edge = material('侧条', (.211,.186,.161), .48)
    wood = material('桌心', (.129,.118,.109), .46)
    block('桌板', (0,-9,-2.84), (172,90,5), dark, .61)
    for k in range(9):
        block('板心', (0,31-10*k,-.27), (171.9,9.99,.54), wood,.061)
    for y in (33.5,34.1,-39,-40):
        block('压边', (0,y,.014), (171.92,.12,.03), edge,.01)
    glaze = material('茶白',(.435,.452,.463),.29)
    # 十字餐垫外的杯和筷枕，留在翼与翼之间的两个空角里。
    turn('杯', (-16.7,17.8,0), [(0,.3),(2.2,.3),(2.35,.03),(2.72,.03),(2.94,.6),
                (3.44,2.),(3.68,3.98),(3.76,4.72),(3.74,4.88),(3.57,4.96),
                (3.39,4.86),(3.42,4.11),(3.37,3.89),(0,3.89)],glaze,72,bands=(dark,{7,8,12}))
    block('筷枕',(14.8,23.1,.66),(4.2,1.75,1.32),glaze,.47)
    for sign in (-1,1):
        stick = turn('筷', (14.48+.52*sign,11.3,.22), [(0,0),(.17,0),(.205,.14),
                (.347,19.4),(.36,20.14),(.382,21.02),(.32,21.27),(0,21.27)],
                dark,16,bands=(edge,{3,5}))
        stick.rotation_euler = (-pi/2+.117,0,-.018-.011*sign)


def window(material=material):
    wood = material('棂', (.071,.068,.066))
    inlay = material('棂口', (.183,.164,.137))
    sky = material('余晖',(.38,.427,.485),.74,.29)
    slate = material('远山',(.193,.229,.271),.82,.32)
    ink = material('近山',(.098,.127,.156),.82,.22)
    pin = material('人家', (.891,.702,.532),.4,1.21)
    block('窗台',(0,40,1.23),(224,6,2.46),wood,.32)
    block('槛下',(0,42,-34),(224,3,70),inlay,.18)
    block('天光',(0,114,42),(460,1,200),sky,.15)
    rng = Random(88)
    for j, m in enumerate((slate,ink,wood)):
        c = Carving()
        ridge = []
        for k in range(181):
            x = -174 + k*1.92
            h = 23 - 6*j + 4.86*sin(.163*x+j) + 2.12*cos(x*.41+j) + rng.uniform(-1.5,1.5)
            ridge.append((x,h))
        c.stamp(m,[(-174,-16),*ridge, (172,-16)],0,1)
        if j == 2:
            for k in range(50):
                x = -93+k*3.73
                z = rng.uniform(4.7,9.6)
                c.stamp(ink,[(x,-4),(x,z),(x+1.5,z+1.1),(x+3,z),(x+3,-4)],1.,.65)
                for dx in (.38,1.1,2.1):
                    c.box(pin,x+dx,z-1.06,.35,.65,1.65,.37)
        hills = c.build('远山')
        hills.rotation_euler.x = pi/2
        hills.location.y = 84-j*12
    for n in range(-13,14):
        x = n*8.6 + 3.95
        w = 1.34 if n%4 == 2 else .61
        block('窗棂',(x,41,42),(w,1.3,81),wood,.139)
        if w > 1:
            block('企口',(x+.34,40.36,42),(.21,.22,81),inlay,.055)
    for z in (3.2,5.14,17.4,30.1,43.2,46):
        block('窗档',(0,41,z),(224,1.36,.83),wood,.14)

    lantern = material('绢灯',(.624,.521,.414),.5,.34)
    for x,y,z in ((-43,33,25),(-23,35,17.8),(11,36,31),(38,32,22)):
        turn('吊线',(x,y,z), [(0,0),(.055,0),(.055,40),(0,40)],wood,8)
        turn('笼灯',(x,y,z), [(0,-5.46),(.16,-5.46),(.31,-3.43),(1.16,-3.4),
                        (1.21,-2.99),(2.02,-2.53),(2.61,-1.66),(2.78,0),
                        (2.61,1.66),(2.02,2.53),(1.21,2.99),(1.16,3.4),(0,3.4)],
             lantern,48,bands=(wood,{0,1,2,3,10,11}))
        for dz,r in ((-1.66,2.61),(0,2.78),(1.66,2.61)):
            turn('灯骨',(x,y,z+dz),[(0,0),(r+.042,0),(r+.042,.063),(0,.063)],inlay,48)


def lamp(name, xyz, power, radius, color, target=None):
    data = bpy.data.lights.new(name, 'AREA' if target else 'POINT')
    data.energy = power
    data.color = color
    o = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(o)
    o.location = xyz
    if target:
        data.shape = 'DISK'
        data.size = radius
        o.rotation_euler = (Vector(target)-Vector(xyz)).to_track_quat('-Z','Y').to_euler()
    else:
        data.shadow_soft_size = radius
    return o


def bind():
    table()
    window()
    lamp('月下',(-27,-23,63),23400,24,(.848,.933,1.),(0,0,12))
    lamp('窗沿',(19,33,38),19700,22,(.82,.878,1.),(0,0,11))
    lamp('沿河',(0,63,46),16800,43,(.795,.881,1.),(0,67,0))
    lamp('勾边',(-37,15,26),7100,12,(1.,.912,.794),(0,0,13))
    glow = lamp('印心',(0,0,0),0,2.48,(1.,.766,.504))
    reveal = lamp('开匣',(0,-1,0),0,4.7,(1.,.81,.57),(0,0,-5))
    fill = lamp('家灯',(26,-32,42),0,28,(1.,.84,.683),(0,0,6))

    def animate(f):
        x,y,z = moon(f).xyz
        glow.location = (x, y-.83, z+1.93)
        glow.data.energy = 45*(1-ramp(f,165,172)) + 199*pulse(f,132,140,150)
        glow.keyframe_insert('location',frame=f+1)
        glow.data.keyframe_insert('energy',frame=f+1)
        reveal.location.z = bed(f)+16.1
        reveal.data.energy = 840*pulse(f, 181, 189, 202)
        reveal.keyframe_insert('location',index=2,frame=f+1)
        reveal.data.keyframe_insert('energy',frame=f+1)
        fill.data.energy = 5600 + 18500*ramp(f,173,206) + 11700*pulse(f,197,204,213)
        fill.data.keyframe_insert('energy',frame=f+1)
    return animate
