"""单杯与油条套餐共用的青花豆浆盏。单位厘米；原点为杯底接触面中心。"""
from math import cos, exp, hypot, pi, sin
from random import Random

from kitchen import Kitchen


def _side(z):
    # 外壁釉彩和胎体共用同一条母线，避免近看时贴花浮起来或穿进杯壁。
    return 4.09 + .073*(z-1.82)


def _blue(k):
    # 在杯身上按弧长落笔。茎分节，叶由浓到淡、叶脉两侧不等宽。
    def stroke(a, b, width, bend, tint, tag="竹影"):
        x, z = a
        dx, dz = b[0]-x, b[1]-z
        length = hypot(dx, dz)

        def point(u, v):
            belly = sin(pi*u)
            broad = .035 + belly**.78*(1.27-.48*u) if tag == "竹影" else 1.
            across = bend*belly + width*broad*(v-.39)
            h = z+u*dz+dx*across/length
            angle = -1.50+(x+u*dx-dz*across/length)/4.32
            r = _side(h)+.0056
            return r*cos(angle), r*sin(angle), h

        def ink(x, y, z):
            fade = .28+.23*sin(3.1*x+.57*z)+.12*cos(z*5.3+x*4.7)
            return k.mix(tint, '93b9c1', fade)

        k.grid("青弦纹 · "+tag, 14, 1, point, ink if tag == "竹影" else tint,
               wrap_u=False, rough=.24)

    for a, b in [((-2.62, 1.92), (-2., 3.49)), ((-1.97, 3.58), (-1.55, 4.74)),
                 ((-1.51, 4.84), (-.76, 6.52)), ((-2.02, 3.56), (-3.51, 4.68)),
                 ((-1.48, 4.81), (1.6, 5.85)), ((-1.99, 3.57), (.99, 4.23)),
                 ((-.4, 4.08), (1.46, 3.54))]:
        stroke(a, b, .13 if a[0] < -1.5 and b[0] < 0 else .067, .075, '143e6c')
    for x, z in [(-2., 3.53), (-1.55, 4.80)]:
        stroke((x-.14,z), (x+.13,z+.04), .075, -.045, '173559', '竹节')
    for j, (x, z, x1, z1, w, b) in enumerate([
        (-2.52,4.1,-4.7,3.63,.26,-.32), (-2.56,4.15,-4.18,5.42,.34,-.15),
        (-2.24,3.88,-2.71,5.84,.29,.25), (-1.79,4.97,-2.58,6.48,.23,.16),
        (-1.09,5.09,-.33,6.49,.25,.21), (-.57,5.26,.92,6.47,.29,.15),
        (-.41,5.32,1.43,4.92,.4,.15), (.52,5.69,2.81,5.05,.36,.29),
        (.9,5.77,2.98,6.28,.23,.1), (-1.38,3.78,-.62,2.04,.38,-.28),
        (-1.1,3.86,.21,2.6,.24,-.14), (-.42,4.09,.49,4.78,.22,.08),
        (.04,3.98,1.44,2.68,.34,.19), (.63,3.85,2.82,3.37,.29,.16),
        (.94,4.25,2.63,4.51,.27,.11), (-3.,4.35,-3.39,2.75,.34,-.16),
    ]):
        stroke((x,z), (x1,z1), w, b, '14396c' if j % 3 else '335783')
    # 一枚窑款，米白留空，不把字压到小图里。
    for r, lo, hi in [(2.83,2.23,2.93),(3.36,2.26,2.96),(3.06,2.41,2.8)]:
        stroke((r,lo),(r,hi),.13,0.,'a34029','窑款')
    for z in (2.28,2.9):
        stroke((2.81,z),(3.37,z+.02),.13,0.,'a34029','窑款')


def _pour(k):
    # 内沿挂浆稍高，泡沫沿着倾倒方向分簇，留出一块平静的奶面。
    def milk(x, y, z):
        r = hypot(x,y)
        edge = max(0., (r-3.96)/.46)
        base = k.mix('ffedc0', 'deb375', edge**2)
        return k.mix(base, 'fffae3', .29+.19*sin(.87*x+.6*y)+.12*cos(1.55*x-.73*y))
    k.lathe('豆浆', [(0,6.3),(4.34,6.3),(4.405,6.96),(4.392,7.058),
                  (4.34,6.997),(4.24,6.966),(4.15,6.96),(3.98,6.96),
                  (3.74,6.961),(3.5,6.96),(3.25,6.96),(3.,6.96),
                  (2.78,6.96),(2.56,6.96),(2.25,6.96),(1.9,6.96),(0.,6.96)],
            milk, seg=80, rough=.245)
    rng = Random(1919)
    foam = []
    for center, spread, radius, attempts in [
            (2.11,.92,4.14,163), (-.73,.49,4.10,96), (.38,.18,3.92,18),
            (2.0,.42,3.46,26), (-1.17,.25,3.31,9)]:
        for _ in range(attempts):
            a = rng.uniform(center-spread,center+spread)
            size = .035 + .128*rng.random()**3
            distance = radius-size-rng.random()**2*(.28+.61*cos((a-center)/spread*1.54)**2)
            x, y = distance*cos(a), distance*sin(a)
            if any(hypot(x-u,y-v)<.98*(size+s) for u,v,s in foam):
                continue
            foam.append((x,y,size))
            # 圆泡的边缘泛亮，表面中心稍透出豆色，不做一圈悬空的小球。
            with k.place(offset=(x,y,6.96),scale=size):
                k.lathe('豆香泡沫', [(0.,-.09),(.95,-.09),(1.,.064),(.74,.24),(0.,.163)],
                        lambda a,b,h: k.mix('e7cc9d','fffef3',1.-abs(h-.24)*3.8),
                        seg=8 if size > .1 else 6, rough=.24)


def cup(k):
    def glaze(x, y, z):
        wash = .09*sin(x*.95+y*.57)+.035*cos(3*y-1.1*z)
        return k.mix('81b5b3','fff9e9',.17+.79*(1.-exp(-.48*z))+wash)
    k.lathe('青釉 · 豆浆杯', [
        (0,.205),(2.68,.205),(2.75,.105),(2.79,.02),(2.83,0),(3.12,0),
        (3.22,.065),(3.25,.24),(3.58,.41),(3.87,.74),(4.,1.11),
        (4.055,1.49),(_side(1.82),1.82),(_side(3.6),3.6),(_side(5.2),5.2),
        (_side(6.9),6.9),(4.52,7.27),(4.603,7.58),(4.59,7.65),(4.52,7.70),
        (4.461,7.684),(4.414,7.6),(4.375,7.29),(4.31,6.94),
        (4.16,5.14),(3.92,1.92),(3.8,1.34),(3.61,1.03),(3.22,.81),(0,.81)],
        glaze, seg=80, rough=.235)
    for h, width in [(1.12,.105),(6.86,.05),(7.04,.105)]:
        r = 4.025 if h < 1.82 else _side(h)+.018
        k.lathe('靛青线', [(r,h),(r+.009,h+width)],'27527b',seg=80,rough=.24)
    k.lathe('描金口',[(4.612,7.55),(4.603,7.668),(4.53,7.711)],'bb8245',seg=80,rough=.22)
    _blue(k)
    path, radii = [], []
    for i in range(29):
        u = i/28
        path.append((4.27-.44*u+3.09*sin(pi*u)**.91,0.,4.08+2.43*cos(pi*u)+.53*sin(2*pi*u)))
        radii.append(.31+.18*abs(2*u-1)**4+.035*cos(pi*u))
    k.tube('青釉 · 把手', path, radii, glaze, sides=12, rough=.23)
    _pour(k)


def soy_milk():
    """单品添一只瓷托；套餐中的同一杯直接落桌。"""
    k = Kitchen()
    k.plate(15.5)
    cup(k)
    k.validate()
    return k
