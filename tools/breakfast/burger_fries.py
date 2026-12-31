"""美式牛肉堡和另盘现炸薯条。厘米制，Z 向上。"""
from math import atan, cos, hypot, pi, sin, sqrt, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface
from picnic import _skin


def _rounds(k, name, segments, profile, point, color, rough):
    """从下往上沿轴截面扫一圈，收口和表皮共用顶点。"""
    verts = [point(tau*i/segments, r, z) for r, z in profile for i in range(segments)]
    faces = []
    for j in range(len(profile)-1):
        for i in range(segments):
            a, b = j*segments+i, j*segments+(i+1) % segments
            # 内收的上表面改从另一角剖分，贴合起皱薄叶下表面的同一条对角线。
            if profile[j+1][0] < profile[j][0]:
                faces.append((b, b+segments, a+segments, a))
            else:
                faces.append((a, b, b+segments, a+segments))
    return k.mesh(name, verts, faces, color, rough=rough)


def _bun(k, crown):
    if crown:
        profile = [(0, 0), (4.53, 0), (5.02, .025), (5.28, .13), (5.4, .38)]
        profile += [(5.45*cos(i*pi/40), .66 + 2.93*sin(i*pi/40)**.84) for i in range(21)]
    else:
        profile = [(0, 0), (4.5, 0), (4.87, .025), (5.13, .13), (5.27, .29),
                   (5.38, .59), (5.43, .89), (5.45, 1.22), (5.4, 1.38),
                   (5.31, 1.44), (5.12, 1.47), (4.56, 1.47), (0, 1.47)]

    def crust(t, r, z):
        r *= 1 + .008*sin(3*t+z) + .005*cos(7*t-.4*z) + .003*sin(15*t+1.4*z)
        x, y = r*cos(t), r*sin(t)
        rise = .052*sin(.81*x+.35*y) + .033*cos(2*y-x) + .019*sin(4*x+3*y)
        if crown:
            z += rise * min(1., z)
        return x, y, z

    def toast(x, y, z):
        # 侧腰略浅，切口保留面瓤；顶面有一层烤过的蛋液。
        d = .07*sin(1.82*x+.9*y+z) + .06*cos(2.5*y-2*x) + .055*sin(8*y-5*x)
        if crown:
            brown = .27+.66*z/3.59 - .14*cos(2*z-1.) + d
            crumb = 1.-5*z
        else:
            brown = .24+.32*cos(2.6*z+.58)+.54*z + d
            crumb = (z-1.36)*8
        shell = k.mix("ffda79", "ae470d", brown)
        return k.mix(shell, "ffe2a4", crumb)

    if not crown:
        _rounds(k, "面包底", 64, profile, crust, toast, .55)
        return
    with k.place((-.075, .24, 4.73)):
        dome = _rounds(k, "芝麻包顶", 80, profile, crust, toast, .35)
    surface = _Surface()
    surface.add(dome)
    rng = Random(317)
    seeds = []
    for _ in range(250):
        a, r = rng.random()*tau, 4.9*sqrt(rng.random())
        x, y = r*cos(a)-.075, r*sin(a)+.24
        if any(hypot(x-u, y-v) < .42 for u, v in seeds):
            continue
        seeds.append((x, y))
        # 在芝麻自身的长、短轴上取表皮斜率，把扁籽的底面嵌在包皮里。
        turn = rng.uniform(0, pi)
        dx, dy = .07*cos(turn), .07*sin(turn)
        pitch = -atan((surface(x+dx, y+dy)-surface(x-dx, y-dy))/.14)
        roll = atan((surface(x-dy, y+dx)-surface(x+dy, y-dx))/.14*cos(pitch))
        k.ell("白芝麻", (x, y, surface(x, y)+.021), (rng.uniform(.15, .19), .083, .056),
              rng.choice(("ffedbe", "ffe3a2", "fff4c7")), seg=7, rings=4,
              rot=(roll, pitch, turn), rough=.54)
        if len(seeds) == 88:
            break


def _patty(k):
    # 压平两面以承接面包和切达片，侧面保留粗绞肉的凹坑与深煎纹。
    profile = [(0, 1.45), (4.93, 1.45), (5.25, 1.51), (5.42, 1.60)]
    profile += [(5.49+.082*sin(pi*i/8), 1.73+.15*i) for i in range(9)]
    profile += [(5.4, 3.11), (5.17, 3.23), (4.75, 3.28), (0, 3.28)]
    rng = Random(262)

    def edge(t, r, z):
        if r > 5:
            r += .077*sin(9*t)+.06*cos(21*t+2*z)+rng.uniform(-.117, .117)
            z += rng.uniform(-.047, .047)
        return r*cos(t), r*sin(t), z

    def sear(x, y, z):
        char = max(0., cos(4.2*x+1.75*y-.45*z))**5
        edge = min(z-1.45, 3.28-z)
        roast = .43 + rng.uniform(-.42, .42) + .14*sin(5*x+y+3*z)
        return k.mix("3a180e", "b66832", roast-.45*char+.16*edge)

    _rounds(k, "煎牛肉饼", 132, profile, edge, sear, .39)


def _cheddar(k):
    # 由方片中心向四周铺展。越过肉饼边缘，余出的片长逐渐转为下垂的高度。
    radial = [0., .67, .76, .81, .86, .91, .958, .99]
    profile = [(r, 0.) for r in radial]+[(1., .055), (1., .184)]
    profile += [(r, .24) for r in reversed(radial)]

    def drape(t, r, h):
        angle = t-.53
        s = 5.49*r/(cos(angle)**20 + sin(angle)**20)**.05
        extra = max(0., s-5.49)
        reach = s-extra + extra/(1+.93*extra)
        drop = (.55+.065*cos(3*t))*extra**1.48
        return reach*cos(t), reach*sin(t), 3.26+h-drop

    def cheddar(x, y, z):
        return k.mix("ffa20e", "ffe345", .50+.2*cos(.88*x+2*y)+.10*(z-3))

    _rounds(k, "切达芝士", 96, profile, drape, cheddar, .27)


def _tomato(k):
    profile = [(0, 0), (4.6, 0), (5.01, .04), (5.13, .14), (5.16, .49),
               (5.12, .79), (5.04, .86), (4.65, .88), (0, .88)]

    def slice_edge(t, r, z):
        r *= 1+.024*cos(4*t)+.014*sin(7*t+1.)
        return r*cos(t), r*sin(t), z

    def tomato(x, y, z):
        return k.mix("f31f0e", "ff7740", .09+.13*sin(4*x-y) + 1.23*abs(z-.43))

    with k.place((.13, -.62, 3.48)):
        _rounds(k, "番茄片", 72, profile, slice_edge, tomato, .24)


def _lettuce(k, upper):
    # 中间被面包压住，只有探出汉堡的叶缘展开，外层向下、里层向上翻。
    sign = 1 if upper else -1
    start = 4.54 if upper else 4.34
    rings = [0, 3.79, 4.76, 5.05, 5.31, 5.60, 5.93, 6.22]
    profile = [(r, 0) for r in rings]+[(r, .215) for r in reversed(rings)]

    def leaf(t, r, h):
        fold = max(0., (r-4.76)/1.46)
        lobes = .42*cos(4*t+sign) + .21*sin(9*t+2*sign) + .115*cos(19*t)
        r += max(-.54, lobes)*fold
        # 前沿两片叶子错开，留出横切的番茄红边。
        r *= 1 - (.081 if upper else .185)*max(0., -sin(t+.12))**2
        wave = sin(14*t+sign+r)+.57*sin(22*t-2*r+sign)
        x, y = r*cos(t), r*sin(t)
        # 上下面的压痕分别沿着顶包和番茄的偏心轮廓，留出实际夹紧的面积。
        distance = hypot(x+.075, y-.24) if upper else hypot(x-.13, y+.62)
        curl = min(1., max(0., distance-5.28))*(.37+.16*sin(7*t+sign)+.24*wave)
        z = start+.1075+(h-.1075)*(1-.53*fold) + sign*max(0., curl)
        return x, y, z

    def green(x, y, z):
        rib = max(0., cos(5.6*x+2*y))**4
        light = .49+.21*sin(x-2.5*y) + .18*cos(4*x+3*y) + .14*sign + .20*rib
        return k.mix("308030", "b1e653", light)

    _rounds(k, "卷边生菜", 96, profile, leaf, green, .43)


def burger(k: Kitchen):
    k.plate(18)
    _bun(k, False)
    _patty(k)
    _cheddar(k)
    _tomato(k)
    _lettuce(k, False)
    _lettuce(k, True)
    _bun(k, True)


def _ketchup(k):
    with k.place((5.18, -3.42, 0)):
        profile = [(0, 0), (1.52, 0), (1.62, .05), (1.73, .17), (2.09, 1.12),
                   (2.11, 1.26), (2.04, 1.34), (1.96, 1.34), (1.89, 1.27),
                   (1.87, 1.14), (1.67, .53), (1.52, .34), (1.37, .28), (0, .28)]
        k.lathe("青釉 · 蘸碟", profile, lambda x, y, z: k.mix("bdd4cd", "fffcf0", .6+.3*sin(x+y)),
                seg=48, rough=.235)
        profile = [(0, .28), (1.35, .28), (1.51, .35), (1.66, .54), (1.78, .92)]
        profile += [(1.75*(1-i/12), 1+.45*i/12) for i in range(13)]

        def swirl(t, r, z):
            if z >= 1:
                z += (.10*sin(t+5*r)+.04*sin(3*t+r))*min(1., 2*r, 3*(1.76-r))
                return r*cos(t)+.27*(1.-r/1.75), r*sin(t)-.17*(1.-r/1.75), z
            return r*cos(t), r*sin(t), z

        def red(x, y, z):
            return k.mix("920f03", "ea2810", .18+.44*(z-.3)+.12*cos(x+2*y))

        _rounds(k, "酱汁底 · 番茄酱", 48, profile, swirl, red, .18)


# 每对端点指定一根的落位和朝向，倾角由已有的薯条托出。
# 前排向外摊开，后落的斜搭在中间，空出右边蘸取的位置。
_CUTS = (
    (-5.99, 0.97, -4.81, -4.10), (-3.11, -3.31, -3.68, 4.61),
    (-0.44, -4.26, 0.88, 4.32), (-1.63, -4.99, -2.43, 1.34),
    (-0.10, -5.74, 2.96, 1.68), (-2.72, 1.29, -1.09, 6.84),
    (-0.88, -2.65, -0.07, 5.55), (5.54, 2.00, 0.76, 5.43),
    (-0.78, 0.44, 4.43, -0.26), (0.56, 3.08, 5.05, 0.58),
    (-5.62, 4.00, -4.00, -2.62), (0.16, 5.64, -2.15, -1.79),
    (-5.08, -3.70, 1.46, -2.59), (1.49, 5.04, 6.22, 2.02),
    (-6.64, -2.49, -2.09, 4.37), (-5.39, -0.90, 1.29, -5.33),
    (-0.21, -1.48, 4.88, 2.24), (-1.82, -1.89, 3.11, 4.45),
    (-5.74, 1.25, -2.10, 6.34), (-2.57, 6.26, -0.94, 0.44),
    (-5.83, -1.93, -0.93, -5.67), (-1.03, -5.15, 3.27, 0.55),
    (-4.01, 3.27, -4.01, -2.07), (-3.35, 0.82, 5.97, 2.21),
    (-4.80, 3.94, 2.83, 2.30), (-2.26, -3.51, 3.20, 0.85),
    (-3.96, 5.19, 4.26, 3.33), (-4.83, -2.46, 0.29, -2.27),
    (-2.98, 2.28, 1.72, -2.66), (-1.77, 0.80, 0.08, -4.84),
)


def _fry(k, surface, rng, x0, y0, x1, y1):
    # 沿长轴扫带小圆角的方截面，薯肉较浅，薄棱、短切头先上色。
    length = hypot(x1-x0, y1-y0)
    ux, uy = (x1-x0)/length, (y1-y0)/length
    x, y = (x0+x1)*.5, (y0+y1)*.5
    width, thick = rng.uniform(.383, .457), rng.uniform(.354, .43)
    bend, twist, phase = rng.uniform(-.42, .42), rng.uniform(-.31, .31), rng.uniform(0, tau)
    hue = rng.uniform(-.135, .14)
    first, last = rng.uniform(.32, .63), rng.uniform(.32, .63)
    cross = []
    edge = [(-.68, -1.), (0, -1.), (.68, -1.), (.925, -.925)]
    for _ in range(4):
        cross.extend(edge)
        edge = [(-b, a) for a, b in edge]
    rows, colors, supports = [], {}, []
    ends = [(0., .79), (.08, .96)]
    steps = max(10, round(length/.55))
    sections = ends + [(.24+(length-.48)*i/steps, 1.) for i in range(steps+1)]
    sections += [(length-d, r) for d, r in reversed(ends)]
    for d, bevel in sections:
        u = 2*d/length-1
        theta = twist*u+.21*sin(phase+.8*d)
        side = bend*(1-u*u) + .069*sin(1.3*d+phase)
        row = []
        for a, b in cross:
            w = bevel*width*a*(1+.083*sin(2*d+b+phase)+.02*sin(13*d+a))
            h = bevel*thick*b*(1+.075*sin(1.2*d+a+phase)+.03*sin(8*d-b))
            shift = side+w*cos(theta)-h*sin(theta)
            z = h*cos(theta)+w*sin(theta) + .115*cos(3*u+phase)
            t = d-length*.5+.072*w*u
            row.append((x+t*ux-shift*uy, y+t*uy+shift*ux, z))
        rows.append(row)
        supports.append((d-length*.5, max(max(0., surface(a, b))-h for a, b, h in row)))

    # 两处支点高度不同，取能越过每个支点且重心最低的坡度。
    height, slope = min((max(h-t*m for t, h in supports), m)
                        for m in (i*.02 for i in range(-16, 17)))
    for (d, bevel), row in zip(sections, rows):
        tip = (first if d <= length*.5 else last)*(1.-bevel)/.21
        for i, (a, b) in enumerate(cross):
            px, py, pz = row[i]
            point = px, py, pz+height+(d-length*.5)*slope
            row[i] = point
            toast = .105+hue + .36*abs(a*b)**3 + tip
            toast += .14*sin(4.6*d+2*a+phase)+rng.uniform(-.155, .155)
            colors[point] = k.mix("ffdc66", "c45d0f", toast)
    _skin(k, "原切薯条", rows, lambda *p: colors.get(p, "ffdb76"), .36)
    surface.add(k.parts[-1])


def french_fries(k: Kitchen):
    k.plate(20.8)
    _ketchup(k)
    surface = _Surface()
    rng = Random(353)
    for cut in _CUTS:
        _fry(k, surface, Random(rng.random()), *cut)
