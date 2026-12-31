"""虾仁滑蛋和三盘家常炒蛋。坐标为厘米，Z 向上。"""
from math import cos, hypot, pi, sin, sqrt, tau

from garden_wok import _lay, _rest
from kitchen import Kitchen
from noodler import _Surface, _scallion


def _toss(k, count, radius):
    """同一铲的菜大致顺着盘沿，内层翻动得更开。"""
    rng = k.rng
    offset = rng.random()*tau
    for i in range(count):
        a = offset+tau*(i+rng.uniform(-.14, .14))/count
        r = radius+rng.uniform(-.34, .34)
        angle = a+pi/2+rng.uniform(-1., 1.)*(1.5-.16*r)+rng.choice((0., pi))
        yield r*cos(a), r*sin(a), angle


def _serve(k, top, where, name, rows, rough, sink, slope):
    # 横截面沿长边前进。让软叶能伏在蛋褶上，脆瓜和虾则保持弧度、斜搭在上面。
    cx, cy, angle = where
    c, s = cos(angle), sin(angle)
    rows = [[((cx+c*x-s*y, cy+s*x+c*y, z), tint) for (x, y, z), tint in row]
            for row in rows]
    # 20.5 cm 青釉碟的平底半径约 8 cm，外侧给落定的偏移留余量。
    reach = max(hypot(x, y) for row in rows for (x, y, _), _ in row)
    if reach > 7.53:
        ratio = 7.53/reach
        rows = [[((ratio*x, ratio*y, z), tint) for (x, y, z), tint in row] for row in rows]
    _lay(k, top, name, rows, rough, sink, slope)


def _silk(k, top, where, size=1.):
    # 推铲时前缘翻上来，折回的唇和下层之间留缝；收口逐渐摊成薄片。
    section = ((1., .02), (.98, .22), (.85, .34), (.72, .37), (.56, .28),
               (.39, .11), (.15, .12), (.19, .24), (.42, .37), (.45, .48),
               (.32, .61), (-.01, .63), (-.24, .52), (-.44, .24), (-.57, .18),
               (-.71, .29), (-.91, .4), (-1., .28), (-1.01, .02), (-.85, -.18),
               (-.56, -.21), (-.21, -.29), (.15, -.26), (.74, -.16))
    rng = k.rng
    phase = rng.random()*tau
    length, width = size*rng.uniform(3.81, 5.06), size*rng.uniform(1.29, 1.89)
    puff = sqrt(size)*rng.uniform(.76, .95)
    skew = rng.uniform(-.39, .39)
    rows = []
    for i in range(16):
        t = sin(pi*(i/15-.5))
        core = (1-t*t)**.45
        wave = sin(4*t+phase)
        breadth = width*(.16+.84*core)*(1+.14*wave+.086*cos(9*t-phase))
        row = []
        for j, (w, h) in enumerate(section):
            flat = t**6
            # 上表面有十八段、底面六段；过渡到椭圆时分别映射到各自半圈。
            a = pi*j/18 if j <= 18 else pi+pi*(j-18)/6
            w = w*(1-flat)+flat*cos(a)
            h = h*(1-flat)+flat*.136*sin(a)
            across = breadth*(w+.21*wave*(1-w*w))+.26*wave
            frill = sin(6*t+3*w+phase)+.55*cos(13*t-4*w-phase)
            z = puff*(h*(1+.18*wave)+core*(.094*frill+.115*w+.16*w*w))
            point = .5*length*t+skew*across, across, z
            tone = .31+.64*h+.124*frill+.12*cos(9*w-phase)
            row.append((point, k.mix("ffab03", "fff474", tone)))
        rows.append(row)
    _serve(k, top, where, "滑蛋褶", rows, .16, .086, .56)


def _egg(k, top, where, size=1.):
    # 油煎的蛋块更碎、更蓬松。边角起泡，局部带一点焦色。
    rng = k.rng
    phase = rng.random()*tau
    length, width = size*rng.uniform(2.69, 3.5), size*rng.uniform(.95, 1.4)
    puff = sqrt(size)*rng.uniform(.86, 1.12)
    skew = rng.uniform(-.31, .31)
    rows = []
    for i in range(11):
        t = sin(pi*(i/10-.5))
        core = (1-t*t)**.46
        edge = .33+.67*core
        wave = sin(3*t+phase)
        frill = .09*sin(8*t+phase)+.081*cos(13*t-phase)
        breadth = width*edge*(1+.13*wave+frill)
        row = []
        for j in range(16):
            a = tau*j/16
            w, h = cos(a), sin(a)
            ridge = cos(6.1*w+phase+1.45*wave+1.3*t)
            bubble = sin(9*t+3*w+phase)*cos(8*w-2*t)
            across = breadth*w+.23*wave+.11*t
            lift = core*(.14*w+.19*w*w+.10*wave+.059*ridge)
            if h > 0:
                lift += edge*h**.55*(.36+.22*ridge*core)
                lift += core*h*.19*bubble
            else:
                lift += .28*edge*h
            point = .5*length*t+skew*across, across, puff*lift
            light = .55+.22*ridge+.2*h+.27*bubble+.08*wave
            tint = k.mix("ffac06", "fff47f", light)
            toast = .65*cos(6*t+2*w+phase)+.44*bubble+.36*w*w-.21
            tint = k.mix(tint, "c56914", toast)
            row.append((point, tint))
        rows.append(row)
    _serve(k, top, where, "炒蛋块", rows, .275, .08, .47)


def _shrimp(k, top, where, size):
    # 去头去壳。根部钝圆，向尾尖收拢，五节肉接缝沿背部留下一线珊瑚色。
    rng = k.rng
    radius, turn = rng.uniform(1.09, 1.22), rng.uniform(4., 4.79)
    phase = tau*rng.random()
    sections = [(0., .39, .06), (.021, .68, .16), (.06, .91, .2)]
    for i in range(5):
        for u, bulge, tint in ((0., .93, .86), (.19, .99, .35), (.55, 1., .03), (.86, .98, .11)):
            sections.append((.095+.17*(i+u), bulge, tint))
    sections += [(.95, .8, .8), (.98, .67, .45), (1., .26, .19)]
    rows = []
    for u, bulge, pigment in sections:
        row = []
        width = bulge*(.74+.065*sin(5*u)-.52*u*u)
        for j in range(14):
            a = tau*j/14
            back, side = cos(a), sin(a)
            angle = turn*(u-.5)-.16*side*side
            # 开背浅沟两侧鼓起，虾腹平缓、颜色偏乳白。
            r = radius+width*(back-.18*max(0., back)**28)
            z = width*.91*side*(1+.09*sin(7*u+phase))
            point = size*r*sin(angle), size*(r*cos(angle)-.26), size*z
            tone = .43+.19*sin(19*u+phase)+.23*side-.17*back
            flesh = k.mix("ffb587", "fff1d5", tone)
            orange = .21*max(0., back)+pigment*(.78+.47*back)+.065*cos(23*u+a)
            row.append((point, k.mix(flesh, "f5561a", orange)))
        rows.append(row)
    _serve(k, top, where, "虾仁", rows, .18, .094, .31)


def shrimp_eggs(k: Kitchen):
    k.plate(20.5)
    top = _Surface()
    for n, r in ((9, 5.39), (4, 2.41), (1, 0.)):
        for spot in _toss(k, n, r):
            _silk(k, top, spot)
    # 几尾先裹进下层的滑蛋，余下的翻在褶间，避免围成一圈。
    _shrimp(k, top, (-4.57, .85, -.57), .94)
    _shrimp(k, top, (3.58, -2.87, .94), .89)
    _shrimp(k, top, (1.83, 3.73, -2.93), .89)
    for spot in ((-2.64, -3.01, .63), (-2.73, 2.51, 1.29), (.56, 1.34, -.49),
                 (3.55, .17, -.74), (.53, -2.17, .03)):
        _silk(k, top, spot, .94)
    for x, y, turn, size in ((-3.8, -1.84, 2.64, .91), (.31, -3.76, -.72, 1.02),
                             (-2.1, 3.51, .38, .92), (4.56, .94, .87, .96),
                             (-1.49, .56, -2.56, 1.06), (1.61, .74, 1.19, 1.08)):
        _shrimp(k, top, (x, y, turn), size)
    _silk(k, top, (-.79, -5.37, -.08), .76)
    for x, y, tilt in ((-4.27, -3.75, .47), (-2.1, -2.31, .22), (2.12, -2.05, .82),
                       (4.19, -1.35, .23), (-4.13, 2.2, .84), (.16, 2.42, .18),
                       (3.45, 2.99, .68), (-.24, -.83, 1.25), (1.01, -1.39, .36)):
        _rest(top, _scallion(k, k.rng, x, y, 0., .272, tilt), .02)


def _pepper(k, top, where):
    # 宽斜刀剖开椒管，油亮的一面卷在外侧。内壁浅，刀口的弧度小于中段。
    rng = k.rng
    length = rng.uniform(2.64, 3.73)
    width, curl = rng.uniform(.77, .99), rng.uniform(.9, 1.46)
    skew = rng.choice((-1, 1))*rng.uniform(.35, .65)
    phase = rng.random()*tau
    face = rng.choice((-1, 1, 1, 1))
    rows = []
    for i in range(10):
        t = 2*i/9-1
        bend = curl*(1-.93*t*t)
        roll = .37*sin(2.6*t+phase)
        wide = width*(1+.12*t+.095*cos(5*t+phase)-.17*t*t)
        row = []
        for h in (1., -1.):
            for j in range(7):
                w = (1-j/3)*h
                a = bend*w
                radius = wide/bend+.149*h
                u = radius*sin(a)
                v = radius*cos(a)-wide/bend
                y = face*(u*cos(roll)-v*sin(roll))+.24*sin(3*t+phase)
                # 斜刀按实际横距走，刀口保持共面，扇形封口才不会穿过内壁。
                x = .5*t*length+skew*y
                z = face*(v*cos(roll)+u*sin(roll))
                wrinkle = sin(6*t+2*w+phase)*cos(3*w+phase)
                if h > 0:
                    tint = k.mix("18661b", "86d92c", .53+.39*wrinkle+.17*t)
                else:
                    tint = k.mix("689b20", "d2e863", .55+.22*wrinkle+.17*w)
                row.append(((x, y, z), tint))
        rows.append(row)
    _serve(k, top, where, "青椒片", rows, .175, .046, .39)


def pepper_eggs(k: Kitchen):
    k.plate(20.5)
    top = _Surface()
    for n, r in ((14, 5.8), (8, 3.19), (3, 1.15), (12, 5.), (7, 2.23), (8, 3.79), (1, .32)):
        for i, spot in enumerate(_toss(k, n, r)):
            if i % 2:
                _pepper(k, top, spot)
            else:
                _egg(k, top, spot, k.rng.uniform(.74, 1.09))
    _egg(k, top, (-.65, -4.57, .28), .76)


def _blade(k, top, where, stem):
    # 韭菜叶是扁带而不是圆葱丝，沿中脉微折；根部色浅、肉厚。
    rng = k.rng
    length = rng.uniform(3.52, 5.33)
    width = rng.uniform(.17, .223) if stem else rng.uniform(.204, .297)
    phase = tau*rng.random()
    rows = []
    for i in range(9):
        t = i/4-1
        roll = .53*sin(2.27*t+phase)
        row = []
        for w, h in ((1., 0.), (.82, 1.), (0., 1.), (-.82, 1.),
                     (-1., 0.), (-.82, -1.), (0., -1.), (.82, -1.)):
            u = width*w*(1-.13*t)
            v = .047*abs(w)+h*(.113 if stem else .057)
            x = length*.5*t+.057*w
            y = u*cos(roll)-v*sin(roll)+.244*sin(2.91*t+phase)
            z = u*sin(roll)+v*cos(roll)
            tone = .47+.18*h+.18*abs(w)+.18*sin(phase+4*t)
            if stem:
                color = k.mix("479119", "c4e552", tone-.36*t)
            else:
                color = k.mix("074024", "359331", tone-.11*t)
            row.append(((x, y, z), color))
        rows.append(row)
    _serve(k, top, where, "韭梗" if stem else "韭叶", rows, .19, .027, .71)


def chive_eggs(k: Kitchen):
    k.plate(20.5)
    top, rng = _Surface(), k.rng
    # 按小把下锅，切口不齐但方向相近。叶、梗一同翻入大块鸡蛋之间。
    for n, r in ((10, 5.64), (6, 2.31), (1, 0.), (9, 5.14),
                 (5, 2.14), (1, 0.), (7, 3.64), (3, 1.27)):
        for i, (x, y, angle) in enumerate(_toss(k, n, r)):
            if i % 5 in (1, 3):
                _egg(k, top, (x, y, angle), rng.uniform(.88, 1.18))
                continue
            for j in range(4):
                shift, step = rng.uniform(-.43, .43), .41*(j-1.5)
                spot = (x+shift*cos(angle)-step*sin(angle), y+shift*sin(angle)+step*cos(angle),
                        angle+rng.uniform(-.21, .21))
                _blade(k, top, spot, j == 1 and i % 3 != 2)
    for spot in ((-.24, -4.45, .41), (-3.73, -.46, 1.16), (2.18, 1.84, -.46),
                 (3.92, -2.45, .84), (-1.37, 3.51, .32), (-.47, -.49, -.96)):
        _egg(k, top, spot, rng.uniform(.83, 1.09))
    for spot in ((-2.27, -4.12, 1.02), (-1.83, -3.92, 1.37), (2.37, -3.29, -.95),
                 (2.77, -3.07, -1.2), (-3.39, 1.61, -.61), (-3.69, 1.26, -.83),
                 (1.48, 1.15, -.35), (.81, 1.52, -.29), (-1.91, -5.6, -.63),
                 (2.42, -5.17, .42), (2.94, -5.24, .01)):
        _blade(k, top, spot, False)


def _melon(k, top, where):
    # 沿瓜身剖半挖瓤再横切。内弧干净，外缘七八道不齐的瘤棱只占瓜肉的外半边。
    rng = k.rng
    radius = rng.uniform(1.48, 1.79)
    bend = rng.uniform(1.35, 1.59)
    phase = rng.random()*tau
    ridges = rng.uniform(6.7, 8.6)
    thick = rng.uniform(.152, .21)
    profile = ((1., -.57), (1., .54), (.92, .94), (.62, 1.), (.09, 1.),
               (0., .71), (0., -.68), (.09, -1.), (.92, -.94))
    rows = []
    for i in range(25):
        t = i/12-1
        angle = t*bend
        ridge = .5+.5*sin(pi*ridges*t+phase+.52*cos(7*t+phase))
        wall = .78+.07*cos(5*t+phase)
        row = []
        for w, h in profile:
            r = radius-.42+wall*w+.29*w**3*ridge
            point = r*sin(angle), r*cos(angle)-.87, thick*h+.11*w*sin(phase)
            tone = .19*sin(4*t+phase)+.16*ridge+.1*h
            if w > .9:
                tint = k.mix("568d21", "a6d134", tone+.41)
            else:
                tint = k.mix("86bb29", "ddf492", .88-.72*w+tone)
            row.append((point, tint))
        rows.append(row)
    _serve(k, top, where, "苦瓜片", rows, .24, .042, .29)


def bitter_melon_eggs(k: Kitchen):
    k.plate(20.5)
    top = _Surface()
    for n, r in ((15, 5.88), (8, 3.25), (3, 1.1), (12, 5.13), (7, 2.36),
                 (1, 0.), (9, 3.99), (5, 1.36)):
        for i, spot in enumerate(_toss(k, n, r)):
            if i % 5 in (1, 4):
                _egg(k, top, spot, k.rng.uniform(.7, 1.06))
            else:
                _melon(k, top, spot)
    for spot in ((-3.38, -.57, .9), (-3.25, -4.91, -.61), (4.31, 4.13, -.99)):
        _egg(k, top, spot, .79)
    _melon(k, top, (1.31, -3.88, .41))
