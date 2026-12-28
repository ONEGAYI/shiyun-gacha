"""弯月蜡封、散开的银箔。只有一枚月牙，从开场一直扣到匣上。"""
from math import acos, cos, pi, sin, tau
from random import Random

import bpy

from tools.fold.clay import Carving, material, mesh, turn, star
from tools.fold.score import bed, moon, pulse, ramp, PRESS, SLAP


def imprint(m, thickness):
    # 两圆相交的实心月牙，内缘和外缘共用尖点。
    r, s, d, phase = 1.84, 1.69, .91, .75
    a = acos((r*r+d*d-s*s)/(2*r*d))
    b = acos((r*r-d*d-s*s)/(2*s*d))
    outer = [phase+a+i*(tau-2*a)/64 for i in range(65)]
    inner = [phase-b-i*(tau-2*b)/64 for i in range(1,64)]
    path = [(r*cos(t), r*sin(t)) for t in outer]
    path += [(d*cos(phase)+s*cos(t), d*sin(phase)+s*sin(t)) for t in inner]
    c = Carving()
    c.stamp(m, path, 0, thickness)
    c.stamp(m, star(.48,.33,.54), 0, thickness*.72)
    return c


def stamp():
    wax = material('暖蜡', (.393,.264,.166), .27)
    rim = material('印脊', (.632,.514,.348), .32)
    def edge(a, r, z, amount):
        r *= 1+amount*(.051*sin(5*a+.3)+.035*cos(9*a)+.034*cos(11*a+.7))
        return r*cos(a), r*sin(a), z
    return turn('月印', (0,0,0), [
        (0,0), (3.25,0,1), (3.46,.08,1), (3.47,.18,1), (3.35,.33,1), (3.19,.41,.72),
        (3.11,.43,.44), (2.95,.38,.07), (2.87,.27,0), (2.81,.28,0), (2.78,.47,0),
        (2.68,.47,0), (2.63,.32,0), (2.58,.40,0), (0,.40)
    ], wax, 128, shape=edge, bands=(rim, {5,9,10,11}))


def flakes():
    # 薄片经中线压低，两面在旋转中依次接光。
    ivory = material('碎月', (.96,.815,.512), .38, 1.75)
    foil = material('暗箔', (.42,.39,.32), .36)
    rng = Random(28)
    template = mesh('银屑', None,
                    [(-.19,0,0),(0,-.54,.12),(.16,0,0),(0,.65,.07)],
                    [(0,1,3),(1,2,3)], [ivory,foil])
    template.data.polygons[1].material_index = 1
    for i in range(52):
        o = template
        if i:
            o = template.copy()
            bpy.context.collection.objects.link(o)
        yield o, tau*(i+rng.random())/52, rng.random(), rng.random(), rng.random()


def bind():
    moonlight = material('月华', (.99,.865,.625), .32, 3.6)
    sign = imprint(moonlight,.25).build('月牙', bevel=.039)
    wax = stamp()
    motes = list(flakes())

    def animate(f):
        m = moon(f)
        sign.location = m.xyz
        sign.rotation_euler = (m.tilt,0,m.turn)
        sign.scale = (m.size,)*3
        spread = ramp(f, PRESS-2, PRESS+3) + .083*pulse(f, PRESS, PRESS+3, PRESS+9)
        fade = 1-ramp(f, 166, 171)
        wax.scale = (spread*fade, spread*fade, fade*ramp(f, PRESS-2, PRESS))
        wax.location.z = bed(f)+8.64
        wax.keyframe_insert('location',index=2,frame=f+1)
        wax.keyframe_insert('scale',frame=f+1)
        for key in ('location','rotation_euler','scale'):
            sign.keyframe_insert(key,frame=f+1)
        # 散印的碎片先升过纸口，在墙外翻时下沉。落桌气流再把它们卷向餐垫的周边。
        if 163 <= f <= 239:
            for o, a, u, v, w in motes:
                t = ramp(f, 166+4*v, 187)
                flight = ramp(f, 190, SLAP)
                gust = ramp(f, SLAP-1, 231)
                r = 1.5+1.55*u + t*(2+2*v) + flight*(7.46+.86*v) + gust*(4+9*w)
                angle = a + .69*t - .21*flight + gust*.68
                z = 9.4 + (11+4*v)*ramp(f, 167, 180)
                z += (4.5+1.5*w - z)*flight + (4+7*u)*sin(pi*gust)
                scale = (.34+.78*u)*ramp(f, 164+4*w, 171)*(1-ramp(f, 210+15*v, 224+13*w))
                o.scale = (scale,)*3
                o.location = (r*cos(angle), r*sin(angle), bed(f)+z)
                o.rotation_euler = (w+f*(.05+u*.16), v+.21*f, angle+u*6+f*.19)
                for key in ('location','rotation_euler','scale'):
                    o.keyframe_insert(key,frame=f+1)
    return animate
