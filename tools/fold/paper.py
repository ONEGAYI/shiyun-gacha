"""江上灯火为正，叠浪云山为背。四面墙与四张盖纸分别铰接，画不投在屏幕上。"""
from math import atan2, cos, pi, sin, tau
from random import Random

from tools.fold import score
from tools.fold.clay import material, Carving, ellipse, star, turn


class Inks:
    def __init__(self):
        self.lake = material('夜笺', (.078, .100, .137))
        self.ink = material('松烟', (.031, .039, .059))
        self.back = material('裱绫', (.154, .18, .216))
        self.mist = material('暮烟', (.313, .345, .38))
        self.haze = material('流云', (.51, .50, .47))
        self.silver = material('银压线', (.72, .662, .55), .35)
        self.light = material('窗火', (.98, .76, .45), .4, 2.3)
        self.dark = material('水影', (.135, .174, .219), .42)


def stars(c, m, rng, x, y, w, h, n, z):
    for _ in range(n):
        r = .018 + .069*rng.random()**4
        c.stamp(m.light if r > .052 else m.haze,
                star(rng.uniform(x, x+w), rng.uniform(y, y+h), r), z, .008)


def village(c, m):
    rng = Random(272)
    stars(c, m, rng, -9.5, 5.9, 19, 3.75, 55, .007)
    for j in range(12):
        x = rng.uniform(-8., 8.)
        y = 6.2 + (j%4)*.78 + .36*sin(x*.52)
        w = min(rng.uniform(1.2, 4.1), 9.66-abs(x))
        c.stamp(m.haze if j in (0, 6, 9) else m.mist,
                [(x-w,y), (x-.42*w,y+.18), (x-.16*w,y+.14), (x+.21*w,y+.26),
                 (x+.42*w,y+.19), (x+w,y+.22), (x+.30*w,y+.03)], .012, .03+j*.002)
    # 逐层摞起的山体。山脊挑出一条细银边。
    for j, ink in enumerate((m.mist, m.dark, m.back)):
        ridge = []
        for k in range(91):
            x = -9.79 + 19.58*k/90
            y = 5.33 - 1.18*j + .71*sin(1.37*x + j*4) + .35*cos(x*3+j) + rng.uniform(-.17,.17)
            ridge.append((x, y))
        z = .08+j*.107
        c.stamp(ink, [(-9.79, .25), *ridge, (9.79, .25)], .002, z)
        c.line(m.haze, ridge, .041, z+.001, .021)

    def house(x, base, width, levels):
        z = .4 if levels == 1 else .69
        step = 1.24 if levels > 1 else .95+rng.uniform(-.18,.42)
        if levels > 1:
            c.box(m.ink, x-.036, base, .072, levels*step+1.33, z, .06)
            c.stamp(m.light, ellipse(x, base+levels*step+1.26, .066, .095, 12), z+.06, .06)
        for k in range(levels):
            a = width*(1-k*.13)
            y = base + k*step
            c.box(m.ink, x-.6*a, y, 1.2*a, step, .001, z+.01)
            for i in (-2, -1, 0, 1, 2):
                if levels > 1 or rng.random() < .76:
                    c.box(m.light, x+(.21*i-.058)*a, y+.23, .116*a, step*.35, z+.01, .045)
            c.line(m.silver, [(x-.68*a,y+.1), (x+.68*a,y+.1)], .056, z+.012, .06)
            roof = [(x+a*u, y+step-.2 + a*(.43*(1-abs(u))**1.36+.19*u**8))
                    for u in (i/10 for i in range(-10,11))]
            c.stamp(m.ink, [(x-.67*a,y+step-.41), *roof, (x+.67*a,y+step-.41)], z+.01, .134)
            c.line(m.silver, roof, .068, z+.135, .044)
    for j in range(13):
        house(-8.7+1.45*j, .42+rng.uniform(-.22,.3), rng.uniform(.82,1.), 1)
    house(-4.3, -.21, 1.67, 4)
    house(3.8, .27, 1.32, 3)
    # 一孔拱桥下留出水面，灯笼在木栅前。
    arch = [(3.84*cos(i*pi/40), -.54+1.72*sin(i*pi/40)) for i in range(41)]
    intrados = [(2.29*cos(i*pi/40), -.54+1.24*sin(i*pi/40)) for i in range(41)]
    c.stamp(m.ink, arch+intrados[::-1], .012, .935)
    c.line(m.haze, arch, .063, .946, .037)
    c.line(m.silver, intrados, .039, .946, .039)
    c.line(m.haze, [(x, y+.28) for x,y in arch], .034, .94, .042)
    for x,y in arch[4:-3:4]:
        c.box(m.haze, x-.039, y, .078, .38, .94, .045)
    for sign in (-1, 1):
        for i in range(3):
            x = sign*(5.3+i*1.7)
            y = -.85-.76*i
            c.stamp(m.ink, [(x-sign*1.0,y+.5), (x-sign*1.0,1.8+i*.88),
                            (x+sign*.97,2.1+i*.99), (x+sign*.97,y-.2)], .001, .98)
            c.line(m.silver, [(x-sign*1.35,2.02+i*.84), (x-sign*.4,2.09+i*.84),
                              (x+sign*1.1,2.9+i*.84)], .076, .98, .064)
            c.box(m.silver, x-.025, y+.42, .05, 2.35+i*1.6, .98, .045)
            c.stamp(m.light, ellipse(x, y+1.34, .224, .362), 1., .14)
            c.box(m.silver, x-.096, y+.85, .192, .105, 1.02, .06)
    for i in range(155):
        x = rng.uniform(-9.12, 9.12)
        y = rng.uniform(-9.75,-.63)
        c.box(m.dark if i % 5 else m.back, x-.23, y, rng.uniform(.09,.8), .039, .002, .034)


def ripples(parent, m):
    # 六片独立水光交错滑移，保持与折痕共面的视差。
    rng = Random(25)
    layers = []
    for k in range(6):
        c = Carving()
        for x in (-6.97, -5.3, -4.32, -1.18, .57, 3.78, 5.3, 6.97):
            for j in range(4):
                y = -.68-(k+j*6)*.35 + rng.uniform(-.08,.08)
                u = x+rng.uniform(-.27,.27)
                w = rng.uniform(.08,.54)
                h = rng.uniform(.021,.063)
                ink = m.silver if j > 1 or abs(x)<2 else m.light
                c.stamp(ink, [(u-w,y),(u-w*.13,y+h),(u+w,y),(u+w*.18,y-h)], .062, .043)
        layers.append(c.build('浮光', parent))
    return layers


def border(c, m, poly, front, distance):
    sign = 1 if front else -1
    for inset, width in ((.11,.067), (.28,.022)):
        x0, y0 = 0., sum(y for x,y in poly)/4
        path = [(x+inset*(x0-x)/9.8, y+inset*(y0-y)/distance) for x,y in poly]
        for i, a in enumerate(path):
            c.line(m.silver if not front else m.mist, [a,path[i-1]], width, sign*.062, sign*.014)


def brocade(c, m, rect, seed, triangle=False):
    # 纸背的半圆水纹藏进两道金线之内。合盖后相向的两道山脊夹成一扇窗。
    rng = Random(seed)
    height = rect[2][1]
    def span(y):
        return 9.35-(y*.97 if triangle else 0)
    for j in range(6):
        y = .49+j*.95
        for k in range(-6,7):
            x = k*1.69 + (j%2)*.845
            if abs(x) + .82 > span(y+.81):
                continue
            for radius in (.36,.63,.81):
                pts = [(x+radius*cos(i*pi/18), y+radius*sin(i*pi/18)) for i in range(19)]
                c.line(m.mist, pts, .032, -.062, -.005)
    for j, ink in enumerate((m.mist,m.dark,m.lake)):
        h = height * (.39+.1*j) if not triangle else 2.25+.69*j
        ridge = []
        for i in range(51):
            u = i/25-1
            y = h + .56*sin(5*u+seed+j) + .26*sin(11*u+seed) + rng.uniform(-.21,.21)
            ridge.append((u*span(y), y))
        lo = height - (.81 if triangle else .42)
        c.stamp(ink, [(-span(lo),lo), *ridge, (span(lo),lo)], -.067-.003*j, -.003)
        c.line(m.silver, ridge, .064, -.076, -.003-j*.001)
    for _ in range(20):
        y = rng.uniform(.68, 2.07)
        c.stamp(m.silver, star(rng.uniform(-span(y), span(y)), y, rng.uniform(.016,.077)), -.067, -.01)


def coast(c, m, i, lid, height):
    # 正面：北天、南水；两岸的群山沿折痕拐到左右纸页。
    rng = Random(40+2*i+lid)
    if i == 3:
        if lid:
            for _ in range(62):
                y = rng.uniform(.6, 8.72)
                x = rng.uniform(y-9., 9.-y)
                c.stamp(m.silver, star(x, y, rng.uniform(.026,.088)), .063, .032)
        else:
            stars(c, m, rng, -9.47, .42, 18.94, height-.87, 90, .063)
        return
    if i == 2:
        for k in range(87):
            y = rng.uniform(.5, height-.71)
            w = 8.84-y if lid else 8.52
            if w <= .25:
                continue
            c.box(m.dark if k%9 else m.mist, rng.uniform(-w,w), y, rng.uniform(.19,.87), .044, .063, .02)
        return
    sign = 1 if i == 0 else -1
    h = height-.34
    for j, ink in enumerate((m.mist, m.back, m.ink)):
        bank = [(sign*(-.51+j*.89+.51*cos(k*.39)+rng.uniform(-.2,.2)), .36+k*(h-.36)/36)
                for k in range(37)]
        c.stamp(ink, [(5.5*sign,.36), *bank, (5.5*sign,h)], .062+j*.015, .015)
        c.line(m.silver, bank, .056, .107+j*.004, .006)
    for j in range(6):
        c.stamp(m.light, ellipse(2.53*sign,.88+j*(h-1.25)/5, .21,.131,16), .107,.038)
    stars(c, m, rng, -sign*8.8, .47, sign*6.8, h-.64, 65, .063)


def bind():
    m = Inks()
    base = Carving()
    rect = [(-9.91,-9.91), (9.91,-9.91), (9.91,9.91), (-9.91,9.91)]
    base.stamp(m.lake, rect, -.06, .12)
    bottom = base.build('匣底', bevel=.028)
    art = Carving()
    village(art, m)
    city = art.build('江岸', bottom)
    city.location.z = .061
    waves = ripples(city, m)
    wings = []
    for i in range(4):
        p = score.page(i, 0)
        dx, dy = p.direction
        pair = []
        for lid, label in ((False,'壁'), (True,'页')):
            c = Carving()
            poly = p.outline(lid)
            h = poly[2][1]
            c.stamp(m.lake, poly, -.06, .12)
            c.stamp(m.back, poly, -.06, -.002)
            for front in (False, True):
                border(c, m, poly, front, h/2)
            brocade(c, m, poly, (i%2)+lid*2, i >= 2 and lid)
            coast(c, m, i, lid, h)
            leaf = c.build(label+str(i), bottom)
            leaf.rotation_euler.z = atan2(-dx, dy)
            # 两段同轴纸脊封住厚度预留缝。下表面与平铺时的桌面相切。
            ridge = turn('折痕', (-9.84,0,0), [(0,0),(.085,0),(.085,19.68),(0,19.68)],
                         m.silver if lid else m.back, 12)
            ridge.rotation_euler.y = pi/2
            ridge.parent = leaf
            pair.append(leaf)
        wings.append(pair)

    def animate(f):
        bottom.location.z = score.bed(f)
        bottom.keyframe_insert('location', frame=f+1)
        for i,(wall,lid) in enumerate(wings):
            p = score.page(i, f)
            wall.location = p.at(0,0)
            lid.location = p.at(0,0,lid=True)
            wall.rotation_euler.x = p.angle
            lid.rotation_euler.x = p.angle+p.fold
            lid.keyframe_insert('location',frame=f+1)
            for o in (wall,lid):
                o.keyframe_insert('rotation_euler',index=0,frame=f+1)
        # 水乡浮雕随合盖压回纸里，托圈的接触面高于收平后的瓦尖。
        city.scale.z = 1-.91*score.ramp(f, 67, 126)
        city.keyframe_insert('scale',index=2,frame=f+1)
        for j, layer in enumerate(waves):
            layer.location.x = .157*sin(j*6.56+.128*f) + .084*cos(j*2.3+.25*f)
            layer.keyframe_insert('location',index=0,frame=f+1)
    return animate
