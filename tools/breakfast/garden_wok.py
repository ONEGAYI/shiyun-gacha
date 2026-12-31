"""家常下饭菜。先铺主料，再收汁、撒料。Z 向上，单位为厘米。"""
from math import cos, hypot, sin, sqrt, tau
from random import Random

from kitchen import Kitchen
from noodler import _Surface, _scallion


def _rest(top, part, sink=.025):
    """在已有食材的真实表面落料。酱湿的碎屑可以稍微嵌进表面，但不许穿盘。"""
    dz = max(max(0., top(x, y)-sink)-z for x, y, z in part.verts)
    part.verts = [(x, y, z+dz) for x, y, z in part.verts]
    top.add(part)


def _gravy(k, top, name, radius, depth, dark, light):
    # 锅里的芡在盘边变薄、透亮。静止的汁面不跟着菜滑动。
    profile = [(1., 0.), (.981, .1), (.955, .42), (.923, .87), (.9, .97), (.885, 1.)]
    profile += [(i*.05, 1.) for i in range(17, -1, -1)]

    def level(u, v):
        r, h = profile[round(v*(len(profile)-1))]
        a = tau*u
        edge = .18*sin(7*a)+.072*cos(11*a)+.14*sin(3*a)
        d = r*radius+edge*r**11
        x, y = d*cos(a), d*sin(a)
        return x, y, h*(depth+.012*cos(3.3*x+1.2*y)*sin(2.7*y-x))

    def sauce(x, y, z):
        edge = (hypot(x, y)/radius)**10
        swirl = .47*sin(4*x+3*y) + .33*cos(2*y-x) + .2*sin(6*y+7*x)
        return k.mix(dark, light, .29+.53*swirl+.48*edge)

    top.add(k.grid("酱汁底 · "+name, 80, len(profile)-1, level, sauce, rough=.14))


def _mince(k, top, rng, pork):
    """炒散的肉末：一簇里有粗粒和焦碎，两圈不对齐的小棱面挂住酱汁。"""
    name, dark, light = (("猪肉末", "732407", "ffb066") if pork else
                         ("牛肉末", "500c01", "ee6822"))
    # 主料和已落下的肉粒分开探高。遇到已有一层肉的地方就向旁边滚，
    # 不能一粒垫一粒，沿着豆腐的高棱一路堆成小柱子。
    layer = _Surface()
    start = len(k.parts)
    for _ in range(93 if pork else 48):
        angle = rng.random()*tau
        d = 5.77*rng.random()**(.57 if pork else .47)
        x, y = d*cos(angle), d*sin(angle)
        for _ in range(rng.randint(2, 5)):
            size = rng.uniform(.125, .355 if pork else .214)
            cx, cy = x+rng.uniform(-.36, .36), y+rng.uniform(-.36, .36)
            toast = rng.uniform(-.18, .18)

            def grain(u, v):
                r, z = ((0., -.47), (1., -.18), (.92, .39), (0., .76))[round(v*3)]
                a = tau*u + .28*v
                r *= rng.uniform(.7, 1.29)
                return (size*(1.33*r*cos(a)+.27*v), size*(.78*r*sin(a)-.08*v),
                        size*(z+r*rng.uniform(-.19, .17)))

            def sear(a, b, c):
                return k.mix(dark, light, .46+toast+.48*c/size+.24*sin(23*a-17*b))

            with k.place(rot=(0., 0., rng.random()*tau)):
                crumb = k.grid(name, 6, 3, grain, sear, rough=.27)
            for j in range(9):
                a = angle+2.4*j
                dx, dy = cx+.14*j*cos(a), cy+.14*j*sin(a)
                if hypot(dx, dy) > 5.98:
                    continue
                points = [(dx+u, dy+v, z) for u, v, z in crumb.verts]
                base = [top(u, v) for u, v, _ in points]
                # 麻婆的肉臊先找块间的芡汁，只有少数留在豆腐的浅色切面。
                if not pork and j < 5 and max(base) > 1.:
                    continue
                lift = max(max(h, layer(u, v))-z for h, (u, v, z) in zip(base, points))
                if lift <= min(top(dx, dy), max(base))+.94*size:
                    crumb.verts = [(u, v, z+lift-.012) for u, v, z in points]
                    layer.add(crumb)
                    break
            else:
                k.parts.pop()
    for crumb in k.parts[start:]:
        top.add(crumb)


def _curd(k, rng, x, y, turn, stacked):
    # 每个角削出窄的圆肩。保持大切面，不把嫩豆腐捏成圆鼓的豆泡。
    side = [(1., -.27), (1., .32), (.99, .81), (.945, .95), (.81, .99)]
    edge = []
    for _ in range(4):
        edge.extend(side)
        side = [(-b, a) for a, b in side]
    levels = ((0., 0.), (.9, 0.), (1., .067), (1., .38), (1., .55), (1., .68),
              (1., .84), (.991, .919), (.954, .972), (.86, .995), (.58, 1.), (.32, 1.), (0., 1.))
    phase = rng.random()*tau
    height = rng.uniform(.94, 1.05) if stacked else rng.uniform(1.19, 1.42)
    width, depth = rng.uniform(.723, .827), rng.uniform(.702, .81)
    if stacked:
        width, depth = width*1.12, depth*1.1

    def cut(u, v):
        a, b = edge[round(u*len(edge))]
        r, h = levels[round(v*(len(levels)-1))]
        a, b = r*a, r*b
        wobble = sin(4*a+3*b+phase)*cos(6*b-2*h)
        return (width*a*(1+.031*wobble)+.07*h*sin(phase),
                depth*b*(1+.037*cos(3*a+phase-2*b))+.054*a*h,
                h*(height+.091*a*sin(phase)+.11*b*cos(phase)+.04*wobble))

    def glaze(a, b, c):
        fleck = sin(13*a-7*b+phase)*sin(19*b+4*c)
        trail = sin(5*a+4*b+phase)+.51*cos(8*b-11*a)
        # 辣油咬住下缘，顺着一两道小褶爬到豆腐肩上，切开的白芯仍清楚。
        line = (.43 if stacked else .65)+.075*trail+.03*fleck
        oil = .03+.037*fleck+.44*max(0., trail-.67) + 2.8*max(0., line+.21-c/height)
        milk = k.mix("fffef6", "ffedc3", .41+.34*fleck)
        shoulder = max(abs(a)/width, abs(b)/depth)**5
        milk = k.mix(milk, "ffae48", shoulder*(.105+.56*max(0., 1-c/height)))
        # 薄红油先染出浅杏色，肩部稍浓，起伏的切面仍透出嫩白。
        film = .153+.042*sin(3*a-2*b+phase)+.044*shoulder+.2*max(0., .93-c/height)
        milk = k.mix(milk, "ff7311", film)
        return k.mix(milk, "d93b04", oil)

    tilt = (rng.uniform(-.13, .13), rng.uniform(-.16, .16)) if stacked else (0., 0.)
    with k.place((x, y, 0.), (*tilt, turn)):
        return k.grid("嫩豆腐", len(edge), len(levels)-1, cut, glaze, rough=.2)


def mapo_tofu(k: Kitchen):
    k.plate()
    rng, top = Random(370), _Surface()
    # 底层半浸在红油里，铲底最后落下的几块靠在前一层的棱角上。
    top.add(_curd(k, rng, .63, .04, 1.46, False))
    for i in range(1, 32):
        a = i*2.4+.18
        r = 1.14*sqrt(i+.56)
        turn = a+1.06+.26*cos(2.98*a)
        top.add(_curd(k, rng, r*cos(a), r*sin(a), turn, False))
    for x, y, turn in ((-3.5, -1.24, .49), (-.66, -2.33, -.52), (2.28, -1.6, .04),
                       (-2.3, 1.51, -.23), (.53, .63, .4), (3.33, 1.25, -.41),
                       (.55, 3.49, .63)):
        _rest(top, _curd(k, rng, x, y, turn, True), .052)
    _gravy(k, top, "豆瓣红油", 7.38, .79, "a61402", "ff6403")
    _mince(k, top, rng, False)
    for _ in range(96):
        a, r = tau*rng.random(), 5.6*rng.random()**.69
        x, y = r*cos(a), r*sin(a)
        color = rng.choice(("541d08", "782900", "9b3510"))
        # 椒粉只粘在平缓的切面，不挂在肉末尖角和豆腐边缘。
        z = top(x, y)
        if all(abs(top(x+dx, y+dy)-z) < .045
               for dx, dy in ((-.073, 0), (.073, 0), (0, -.057), (0, .057))):
            speck = k.ell("花椒面", (x, y, z+.026), (.073, .057, .044),
                          color, seg=4, rings=2, rough=.48)
            top.add(speck)
    # 葱圈需要整圈的落脚处，不让葱管只靠一端挂在陡边。
    for _ in range(18):
        size = rng.uniform(.17, .24)
        for _ in range(12):
            a, r = tau*rng.random(), rng.uniform(.45, 5.5)
            x, y = r*cos(a), r*sin(a)
            z = top(x, y)
            if all(abs(top(x+size*cos(i*tau/8), y+size*sin(i*tau/8))-z) < .2 for i in range(8)):
                _rest(top, _scallion(k, rng, x, y, 0., size, rng.uniform(.1, .87)), .016)
                break


def _lay(k, top, name, rows, rough, sink, slope=.63):
    """软茄和脆丝都按横截面探高，架在别的菜上时限制下垂斜率。"""
    n = len(rows[0])
    caps = {}
    heights = []
    for i, row in enumerate(rows):
        points = [p for p, _ in row]
        if i == 0 or i == len(rows)-1:
            caps[i] = tuple(sum(coords)/n for coords in zip(*points))
            points.append(caps[i])
        heights.append(max(max(0., top(x, y)-sink)-z for x, y, z in points))
    for step in (1, -1):
        indices = range(1, len(rows)) if step == 1 else range(len(rows)-2, -1, -1)
        for i in indices:
            j = i-step
            x, y, _ = rows[i][0][0]
            a, b, _ = rows[j][0][0]
            heights[i] = max(heights[i], heights[j]-slope*hypot(x-a, y-b))
    for _ in range(2):
        heights[1:-1] = [max(b, .25*a+.5*b+.25*c)
                         for a, b, c in zip(heights, heights[1:], heights[2:])]

    colors, faces = {}, []
    for i, (row, h) in enumerate(zip(rows, heights)):
        for j, ((x, y, z), tint) in enumerate(row):
            colors[x, y, z+h] = tint
            if i:
                a, b = i*n+j, i*n+(j+1)%n
                faces.append((a-n, b-n, b, a))
    # 软皮收缩后刀口并不完全平整。由截面中心封口，避免扇面从单侧穿过薄边。
    for i, sign in ((0, -1), (len(rows)-1, 1)):
        x, y, z = caps[i]
        index = len(colors)
        colors[x, y, z+heights[i]] = rows[i][0][1]
        for j in range(n):
            faces.append((index, i*n+j, i*n+(j+sign)%n))
    top.add(k.mesh(name, colors, faces, lambda *p: colors[p], rough=rough))


def _eggplant(k, top, rng, x, y, angle, length, bow, roll):
    # 茄瓤吸汁收缩，皮还连成整条弧。两端斜切，露出油润的浅褐瓤。
    outline = ((0, -.94), (.72, -.89), (.93, -.76), (1., -.52), (.97, .5),
               (.92, .58), (.83, .68), (.49, .91), (.03, 1.04), (-.42, .93),
               (-.82, .72), (-.9, .62), (-.96, .49), (-.94, -.59), (-.75, -.82))
    phase = rng.random()*tau
    radius = rng.uniform(.55, .684)
    rows = []
    for t in (-1., -.969, -.832, -.7, -.55, -.39, -.2, 0., .2, .39, .55, .7, .832, .969, 1.):
        row = []
        spin = roll+.53*sin(2.7*t+phase)
        sway = bow*(1-t*t)+.145*sin(3.8*t+phase)
        for i, (w, h) in enumerate(outline):
            wrinkle = sin(7*t+2*w+phase)+.42*cos(13*t-3*h)+.15*sin(27*t+5*h)
            width = radius*(1+.098*wrinkle+.11*t)
            height = radius*(.79+.093*wrinkle+.11*sin(3*t+phase))
            s = .5*length*t+.18*w+.1*h*sin(phase)
            across = sway+width*w*cos(spin)-height*h*sin(spin)
            z = height*h*cos(spin)+width*w*sin(spin)
            point = x+s*cos(angle)-across*sin(angle), y+s*sin(angle)+across*cos(angle), z
            if 6 <= i <= 10 and abs(t) < 1.:
                tint = k.mix("30141e", "733558", .5+.29*wrinkle+.18*h)
            else:
                heat = .58+.21*wrinkle+.19*cos(3*t+phase)+.16*w
                tint = k.mix("a63a0c", "ffdc78", heat)
            row.append((point, tint))
        rows.append(row)
    _lay(k, top, "带皮茄条", rows, .155, .06)


def minced_pork_eggplant(k: Kitchen):
    k.plate()
    rng, top = Random(3925), _Surface()
    # 贴着碟心的底层，弯尖朝外；上面的茄条错向斜搭，翻出皮和切面。
    for i in range(7):
        a = i*tau/7-1.86
        r = 5.55+.19*sin(3*a)
        _eggplant(k, top, rng, r*cos(a), r*sin(a), a+1.49+.32*sin(2*a),
                  5.+.36*cos(1.2*a), -.4*sin(1.33*a), (-1)**i*1.11)
    for i in range(-2, 3):
        _eggplant(k, top, rng, 1.42*i, .25*i, 1.42, 6.2-.52*abs(i), .21, .53*i)
    for position in (
        (-4.2, -1.36, -.71, 5.6, -.49, .38), (-.36, -4.32, .16, 5.47, -.53, 1.36),
        (4.48, -1.4, .96, 5.88, .44, -.23), (-4.44, 2.21, .7, 5.02, .5, -1.56),
        (.2, 4.47, -.13, 5.7, .72, .26), (3.2, 1.68, -.83, 6.35, -.24, 1.22),
        (-1.92, -.34, .72, 6.14, .59, -.54), (.29, -1.14, .99, 5.86, -.63, 1.53),
        (-1.5, 2.08, -.26, 4.93, .2, .63), (1.45, -2.58, .31, 5.62, -.48, -1.72),
        (-2.36, -2.1, -.81, 5.81, -.74, .23), (2.2, .85, .94, 5.38, .4, 1.17),
        (-1.51, -.34, 1.65, 5.51, .48, -1.15), (3.19, -3.51, .62, 6.04, .15, 1.46),
        (-2.29, -4.43, -.59, 5.13, -.68, .53), (.69, .79, .98, 6.03, -.51, -1.75),
    ):
        _eggplant(k, top, rng, *position)
    _gravy(k, top, "肉末酱汁", 7.08, .09, "591b03", "c95916")
    _mince(k, top, rng, True)
    for i in range(9):
        a, r = tau*rng.random(), rng.uniform(1., 4.4)
        _rest(top, _scallion(k, rng, r*cos(a), r*sin(a), 0., .246, rng.random(), red=i < 4))


def _julienne(k, top, rng, x, y, angle, length, bend, green):
    # 一片薄薯切成扁丝。截面跟着切线转，弯到两端仍有完整的平切口。
    section = ((.75, -1.), (1., 0.), (.82, 1.), (-.82, 1.), (-1., 0.), (-.75, -1.))
    width = .128 if green else rng.uniform(.122, .142)
    thick = .069 if green else rng.uniform(.068, .079)
    tilt, phase = rng.uniform(-.48, .48), tau*rng.random()
    radius = .5*length/sin(bend)
    rows = []
    for i in range(11):
        t = i/5-1
        row = []
        spin = tilt+.34*sin(2.8*t+phase)
        turn = t*bend
        side = radius*(cos(turn)-cos(bend))+.213*sin(4.6*t+phase)+.13*sin(2.8*t-.4*phase)
        for w, h in section:
            a, b = width*w*(1+.09*t), thick*h
            offset = a*cos(spin)-b*sin(spin)
            s = (radius+offset)*sin(turn)+.048*w*sin(phase)
            across = side+offset*cos(turn)
            z = a*sin(spin)+b*cos(spin)
            point = x+s*cos(angle)-across*sin(angle), y+s*sin(angle)+across*cos(angle), z
            if green:
                tint = k.mix("54960f", "d3e65d", .41+.34*w+.17*sin(4*t))
            else:
                tint = k.mix("ffc74b", "fff3c8", .61+.14*sin(2*t+phase)+.14*h)
            row.append((point, tint))
        rows.append(row)
    reach = max(hypot(u, v) for row in rows for (u, v, _), _ in row)
    if reach > 7.28:
        # 量整条丝的外轮廓，弧腹也要给落盘的滑动留出位置。
        shrink = 7.28/reach
        rows = [[((u*shrink, v*shrink, z), tint) for (u, v, z), tint in row] for row in rows]
    _lay(k, top, "青椒丝" if green else "土豆丝", rows, .27, .03, slope=.46)


def sour_spicy_potato(k: Kitchen):
    k.plate()
    rng, top = Random(4139), _Surface()
    # 同一铲大致顺向、末梢散开。靠边时沿碟弧搭放，中心几束互相交叠。
    for i in range(47):
        a = 2.4*i
        r = rng.uniform(.24, 1.67) if i % 6 == 3 else rng.uniform(1.8, 5.18)
        bearing = a+1.57+rng.uniform(-.97, .97)*(1.34-.18*r)
        curve = rng.choice((-1., 1.))*rng.uniform(.31, .84)
        for j in range(6):
            angle = bearing+rng.uniform(-.11, .11)
            shift = rng.uniform(-.77, .77)
            step = .246*(j-2.5)
            x = r*cos(a)+shift*cos(angle)-step*sin(angle)
            y = r*sin(a)+shift*sin(angle)+step*cos(angle)
            length = rng.uniform(4.95, 7.42)
            bend = curve+rng.uniform(-.11, .11)
            _julienne(k, top, rng, x, y, angle, length, bend, green=j == 3 and i % 7 == 2)
    # 收勺时散开的几束横过中间，露出细丝软弯的尖。
    for x, y, angle, bend in ((3.4, -.3, .72, -.63), (1., -2.45, .24, .68), (-1.3, 1.54, -.6, -.53)):
        for j in range(5):
            _julienne(k, top, rng, x+rng.uniform(-.52, .52), y+.23*(j-2),
                      angle+rng.uniform(-.12, .12), rng.uniform(5.4, 6.8), bend, green=False)
    for i in range(8):
        a, r = i*2.4, rng.uniform(1.06, 5.36)
        red = i % 4 != 0
        with k.place(scale=(1., 1., .55)):
            ring = _scallion(k, rng, r*cos(a), r*sin(a), 0., .31 if red else .16,
                             rng.uniform(.21, .95), red=red)
        _rest(top, ring)
