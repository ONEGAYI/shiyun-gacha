"""家常豆腐、地三鲜和干煸四季豆。盘面为零，单位为厘米。"""
from dataclasses import replace
from math import cos, hypot, sin, tau

from garden_wok import _gravy, _lay, _rest
from kitchen import Kitchen
from noodler import _Surface
from pork_wok import _solid
from potage import _ear
from simmered_dishes import _potato
from wok_favorites import _aromatics, _sauce


# 21 cm 碟的平底半径 8.19 cm；实物外缘留出 3.68 mm 滑移和网格量化余量。
_FOOD_RADIUS = 7.68


def _nest(top, part, tilt=.42, tips=()):
    """斜搭在邻块上。找能放低重心的小倾角，保持整块刀面的厚度。"""
    size = min(1., _FOOD_RADIUS/max(hypot(x, y) for x, y, _ in part.verts))
    points = [(x*size, y*size, z) for x, y, z in part.verts]
    cx = sum(x for x, _, _ in points)/len(points)
    cy = sum(y for _, y, _ in points)/len(points)
    supports = [(x-cx, y-cy, max(0., top(x, y)-.047)-z) for x, y, z in points]
    if tips:
        # 尖褶可能正落在三角面内部。翻看新片的底面，让下方的尖顶也参与支承。
        ceiling = max(z for _, _, z in points)
        underside = _Surface()
        underside.add(replace(part, verts=[(x, y, ceiling-z) for x, y, z in points],
                              faces=[(a, c, b) for a, b, c in part.faces]))
        for x, y, z in tips:
            depth = underside(x, y)
            if depth >= 0.:
                supports.append((x-cx, y-cy, z+depth-ceiling-.047))

    def height(a, b):
        return max(h-a*x-b*y for x, y, h in supports), a, b

    a = b = 0.
    for step in (tilt*.6, tilt*.29, tilt*.11):
        dz, a, b = min(height(a+dx, b+dy) for dx in (-step, 0., step)
                       for dy in (-step, 0., step))
    part.verts = [(x, y, z+dz+a*(x-cx)+b*(y-cy)) for x, y, z in points]
    top.add(part)


def _pepper(k, red=False):
    """宽切的椒壳带着原来的弧腹，翻出的内侧比皮浅一层。"""
    rng = k.rng
    length, width = rng.uniform(1.31, 1.65), rng.uniform(.92, 1.24)
    phase, up = rng.random()*tau, rng.choice((-1, -1, 1))
    # 薄而弯的切口不能从一个中心点封成扇面。上下表皮各自收至同一条弧线，
    # 沿宽度逐段焊合，两端仍保留椒肉的厚度。
    arch = ((1, 0), (.95, .81), (.67, 1), (0, 1), (-.67, 1), (-.95, .81), (-1, 0))
    profile = arch + tuple((q, -h) for q, h in arch[-2:0:-1])
    rows = (-1, -1, -.94, -.75, -.35, .03, .37, .74, .93, 1, 1)
    colors = {}

    def point(u, v):
        t = rows[round(v*(len(rows)-1))]
        q, h = profile[round(u*len(profile))]
        if v == 0 or v == 1:
            h = 0
        ruffle = sin(4*t+2*q+phase)
        x = length*t+.49*q*cos(phase)+.09*ruffle
        y = width*q*(1+.078*ruffle+.18*t-.13*t**8)+.1*sin(4*t+phase)
        z = .176*h+up*(.36*q*q-.12*t*t)+.112*ruffle+.21*q*t
        light = .35+.19*h*up+.18*ruffle+.26*max(abs(q), abs(t))**8
        color = k.mix("bd0d02", "ff7123", light) if red else k.mix("165815", "afe83d", light)
        colors[x, y, z] = k.mix(color, "783307", max(0., ruffle-.5)*abs(t)**6)
        return x, y, z

    return k.grid("红椒片" if red else "青椒片", len(profile), len(rows)-1, point,
                  lambda *p: colors[p], rough=.18)


def _crumbs(k, top, groups, pork=False):
    # 碎肉与蒜末附在平缓处，不挂在陡边上。
    rng = k.rng
    name, dark, light = (("猪肉末", "5e2009", "f5a960") if pork else
                         ("蒜粒", "c3721a", "fff4b7"))
    for _ in range(groups):
        a, radius = rng.random()*tau, 6.64*rng.random()**.52
        x, y = radius*cos(a), radius*sin(a)
        for _ in range(rng.randint(2, 5) if pork else 1):
            cx, cy = x+rng.uniform(-.46, .46), y+rng.uniform(-.44, .44)
            size = rng.uniform(.13, .27 if pork else .18)
            base = top(cx, cy)
            if base <= 0 or max(top(cx+dx, cy+dy)
                                for dx, dy in ((size, 0), (-size, 0), (0, size), (0, -size))) > base+size:
                continue
            phase = rng.random()*tau

            def crumb(u, v):
                r, z = ((0, -.64), (1., -.36), (.86, .48), (0., .77))[round(3*v)]
                t = u*tau+.4*v
                r *= 1+.22*sin(3*t+phase+v)
                return 1.16*r*cos(t), .85*r*sin(t), z+.21*r*cos(2*t+phase)

            def toast(u, v, w):
                return k.mix(dark, light, .45+.22*w+.19*sin(4*u+6*v)+.17*sin(phase))

            with k.place((cx, cy, 0), (0, 0, phase), size):
                _rest(top, k.grid(name, 6, 3, crumb, toast, rough=.28), .024)


def _tofu(k):
    """三角煎片：两张粗糙的金棕面，窄侧面露出吸过酱的淡黄豆芯。"""
    rng = k.rng
    phase, thick = rng.random()*tau, rng.uniform(.86, 1.04)
    width, depth = rng.uniform(4.62, 5.35), rng.uniform(2.49, 3.08)
    corners = ((-.50, -.35), (.50, -.33), (rng.uniform(-.14, .14), .67))
    outline = []
    for i, (x, y) in enumerate(corners):
        a, b = corners[(i+1) % 3]
        for t in (.033, .077, .163, .27, .39, .51, .62, .73, .83, .914, .971):
            outline.append((width*(x+t*(a-x)), depth*(y+t*(b-y))))
    levels = ((0, 0), (.76, 0), (.94, .035), (.99, .12), (1., .28), (.985, .47),
              (.992, .67), (1., .84), (.96, .961), (.9, 1), (.79, 1), (.67, 1),
              (.55, 1), (.43, 1), (.30, 1), (.16, 1), (0, 1))
    colors = {}

    def point(u, v):
        x, y = outline[round(u*len(outline))]
        r, h = levels[round(v*(len(levels)-1))]
        x, y = r*x, r*y
        fry = sin(13*x+4*y+phase)*sin(14*y-8*x)+.63*cos(7*y+6*x-phase)
        ripple = sin(6*x+3*y+phase)*cos(8*y+2*h)
        z = h*thick+.045*ripple+.039*fry+.09*sin(2*y-x+phase)
        # 煎出的小泡只改变表面高低和火色。窄肩的横向起伏用缓弧，避免翻折。
        p = x+.032*sin(2*y+phase)+.049*h, y+.04*cos(3*x-phase)+.03*sin(x+phase)*h, z
        if .2 < h < .8:
            tint = k.mix("b9490a", "ffe7a5", .56+.31*fry+.18*ripple+.16*h)
        else:
            toast = .68+.34*fry+.23*ripple-.22*r**6+.12*cos(phase)
            tint = k.mix("912706", "ffc15b", toast)
        colors[p] = tint
        return p

    return k.grid("三角煎豆腐", len(outline), len(levels)-1, point,
                  lambda *p: colors[p], rough=.207)


def homestyle_tofu(k: Kitchen):
    k.plate(21)
    rng, top = k.rng, _Surface()
    # 斜放和倒扣的煎片之间给配菜留缝，木耳从低处翻出来。
    for x, y, angle in (
        (5.64, 1.08, 1.75), (2.72, 4.88, 2.3), (-1.54, 5.14, .24), (-4.76, 3.04, 3.68),
        (-5.3, -1.12, -1.21), (-3.27, -4.46, -.65), (.65, -5.31, 2.78), (4.51, -3.29, .84),
        (-.4, -1.94, -.21), (-1.64, .84, -1.16), (1.61, 1.13, 2.49)
    ):
        with k.place((x, y, 0), (0, 0, angle)):
            _nest(top, _tofu(k))
    tips = []
    for x, y, angle in ((-5.62, 1.6, .83), (-2.7, -4.71, -.5), (1.95, -3.46, .42),
                        (.46, 4.9, -.35), (4.75, .98, 1.31)):
        with k.place((x, y, 0), (0, 0, angle), (.94, 1.36, 1.1)):
            _ear(k, tau*rng.random())
            _nest(top, k.parts[-1], .61)
            tips.extend(k.parts[-1].verts)
    for i in range(9):
        a, r = i*2.4-.74, 5.6-.72*(i % 3)
        with k.place((r*cos(a), r*sin(a), 0), (0, 0, a+1.85), (.92, .83, 1.)):
            _nest(top, _pepper(k, i % 2 == 1), .6, tips)
    for x, y, angle in ((-3.58, -.61, .41), (.04, -3.37, 2.64),
                        (3.59, -.24, 1.04), (-1.01, 3.03, 2.7), (.6, .36, -.73)):
        with k.place((x, y, 0), (0, 0, angle)):
            _nest(top, _tofu(k))
    for x, y, red in ((-1.62, -.3, True), (2.46, 2.74, False)):
        with k.place((x, y, 0), (0, 0, 1.16), (.82, .75, .9)):
            _nest(top, _pepper(k, red), .62, tips)
    _crumbs(k, top, 37)
    _gravy(k, top, "豆瓣芡", 7.18, .063, "812006", "e7570b")


def _aubergine(k):
    # 滚刀茄块：两端错向的刀口露出软瓤，顶弧保留一大片紫皮。
    phase = tau*k.rng.random()
    section = ((1, -.15), (1, .24), (.97, .37), (.93, .46), (.77, .76),
               (.45, .95), (.05, 1.), (-.41, .89), (-.74, .72), (-.9, .43),
               (-.93, .35), (-.86, -.11), (-.67, -.65), (-.48, -.85),
               (.04, -.91), (.63, -.83), (.89, -.65))
    rows = (-1, -.96, -.88, -.73, -.51, -.26, -.04, .14, .39, .58, .77, .91, .98, 1)

    def cut(t, q, h):
        wrinkle = sin(8*t+4*q+phase)*cos(5*h+2*t)+.37*cos(18*t-5*q)
        x = 1.54*t+.54*q*t+.4*h*sin(phase)
        y = q*(1.055+.076*wrinkle+.22*t-.17*t**6)+.146*sin(4*t+phase)
        z = .925*h*(1+.14*wrinkle-.11*t-.085*t**6)+.087*cos(4*q-3*t+phase)
        if (h > .29 or q > .94) and abs(t) < 1.:
            tint = k.mix("290e26", "854165", .35+.33*wrinkle+.15*cos(phase))
        else:
            tint = k.mix("9e3e0c", "ffdf8d", .54+.22*wrinkle+.14*h-.18*q+.11*sin(phase))
        return x, y, z, tint

    return _solid(k, "带皮茄块", section, rows, cut, .15)


def di_san_xian(k: Kitchen):
    k.plate(21)
    rng, top = k.rng, _Surface()
    _sauce(k, "蒜香亮芡", 7.21, .059, "561900", "cd6115")
    # 过油的土豆和茄子在底层，椒块夹在中间，最后一铲翻出几块茄皮和切面。
    for r, turn, layer in ((6.12, -.19, "茄薯薯茄薯茄薯茄薯茄椒"), (3.07, .23, "薯茄薯茄薯茄"),
                           (.16, 1.97, "薯"), (4.93, .29, "椒薯椒茄椒椒茄椒薯椒"), (2.12, -.37, "茄椒薯椒")):
        for i, item in enumerate(layer):
            a = i*tau/len(layer)+turn
            x, y = r*cos(a)+rng.uniform(-.14, .14), r*sin(a)+rng.uniform(-.14, .14)
            angle = a+1.57+rng.uniform(-.46, .46)
            if item == "椒":
                with k.place((x, y, 0), (rng.uniform(-.37, .37), .13, angle), .93):
                    _nest(top, _pepper(k), .6)
            elif item == "茄":
                size = rng.uniform(.86, .98)
                with k.place((x, y, 0), (rng.uniform(-1.23, 1.15), 0, angle), size):
                    _nest(top, _aubergine(k), .29)
            else:
                size = (rng.uniform(1.25, 1.5), rng.uniform(1.12, 1.33), rng.uniform(.69, .82))
                with k.place((x, y, 0), (0, .16, angle), size):
                    _nest(top, _potato(k, tau*rng.random()))
    _crumbs(k, top, 62)


def _bean(k, top, x, y, angle, length, bow):
    """鼓起的豆粒之间收腰，失水皱皮沿豆荚的筋线塌下。"""
    phase, radius = tau*k.rng.random(), k.rng.uniform(.357, .414)
    rows = []
    for i in range(23):
        t = i/11-1
        sway = bow*(.39-t*t)+.125*sin(5*t+phase)
        row = []
        for j in range(10):
            a = j*tau/10
            seam = cos(2*a+1.1*t+phase)
            crease = sin(28*t+2*sin(a)+phase)+.43*cos(6*a+8*t)
            blister = sin(9*t+phase)+.74*cos(12*t-3*a)
            r = radius*(1+.096*cos(9*t+phase)+.093*crease-.18*max(0., seam)**7-.071*t**10)
            u = length*t*.5+.083*cos(a+phase)
            v = sway+r*cos(a)
            p = x+u*cos(angle)-v*sin(angle), y+u*sin(angle)+v*cos(angle), .94*r*sin(a)
            tint = k.mix("184a12", "a1cc38", .52+.28*crease+.12*sin(a)+.16*sin(phase))
            tint = k.mix(tint, "823006", (blister-.84)*1.57)
            if i in (0, 22):
                tint = k.mix(tint, "dae863", .62)
            row.append((p, tint))
        rows.append(row)
    # 整条一起缩入平底范围，弯出的腹部也要避开盘沿。
    size = min(1., _FOOD_RADIUS/max(hypot(u, v) for row in rows for (u, v, _), _ in row))
    rows = [[((u*size, v*size, z), tint) for (u, v, z), tint in row] for row in rows]
    _lay(k, top, "干煸四季豆", rows, .193, .045, slope=.49)


def dry_fried_beans(k: Kitchen):
    k.plate(21)
    rng, top = k.rng, _Surface()
    # 同一铲的几根大致同向。放平外层，收勺的几束斜跨在上面。
    for cx, cy, direction, bend in (
        (-1.12, -5.39, -.25, -.78), (5.15, -1.4, 1.23, -1.21), (.75, 5.38, -.18, .96),
        (-5.24, 1.4, 1.55, 1.12), (0, -2.21, -.44, -.84), (-.44, .65, -.26, .71),
        (-3.36, -3.62, -.84, -1.12), (3.6, 3.67, -1., 1.04), (3.48, -3.26, .69, .71),
        (-3.44, 2.78, .58, -1.05), (.21, 2.14, -.37, .81), (-.9, -1.82, .42, -.67),
        (.46, -.48, 1.34, .94), (1.19, .44, -.82, -.98)
    ):
        for j in (-1, 0, 1):
            angle = direction+rng.uniform(-.19, .19)
            x, y = cx-.87*j*sin(angle), cy+.87*j*cos(angle)
            bow = bend+rng.uniform(-.27, .27)
            _bean(k, top, x, y, angle, rng.uniform(5.78, 8.44), bow)
    for x, y in ((1.55, .49), (-3.89, 1.36), (1.37, -4.86), (2.31, 5.56),
                 (-1.32, -1.18), (4.69, .67), (-2.54, 3.89), (-2.89, -4.58),
                 (.39, 2.56), (-5.61, -.43), (4.34, -3.65)):
        start = len(k.parts)
        with k.place((x, y, 0), (0, 0, rng.random()*tau),
                     (rng.uniform(.71, 1.27), .74, .71)):
            _aromatics(k, True)
        _nest(top, k.parts[start], .59)
        for seed in k.parts[start+1:]:
            _rest(top, seed)
    _crumbs(k, top, 82, pork=True)
    _crumbs(k, top, 36)
