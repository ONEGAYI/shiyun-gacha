"""手撕包菜、蒜蓉生菜和醋溜白菜。厘米制，盘心朝 +Z。"""
from collections import defaultdict
from math import cos, exp, floor, hypot, pi, sin, tau
from random import Random

from kitchen import Kitchen
from simmered_dishes import _chilli
from wok_favorites import _sauce


def _turn(a, b, p):
    return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])


def _inside(poly, a, b):
    """在盘面投影里，保留边 a→b 左侧的多边形，交点沿原边插值高度。"""
    out = []
    prev = poly[-1]
    d = _turn(a, b, prev)
    for p in poly:
        h = _turn(a, b, p)
        if (d < 0) != (h < 0):
            t = d/(d-h)
            out.append(tuple(x+t*(y-x) for x, y in zip(prev, p)))
        if h >= 0:
            out.append(p)
        prev, d = p, h
    return out


def _cells(a, b, c):
    x, y, _ = zip(a, b, c)
    for i in range(floor(2*min(x)), floor(2*max(x))+1):
        for j in range(floor(2*min(y)), floor(2*max(y))+1):
            yield i, j


class _Bed:
    """只记朝上的面。狭长的叶褶可能穿过采样点之间，按重叠区域而非几个点探高。"""
    def __init__(self):
        self.cells = defaultdict(set)

    def add(self, part):
        for i, j, n in part.faces:
            face = part.verts[i], part.verts[j], part.verts[n]
            if _turn(*face) > 1e-9:
                for cell in _cells(*face):
                    self.cells[cell].add(face)

    def support(self, points, faces, flex=0.):
        lift = [-z for _, _, z in points]
        edges = set()
        for i, j, n in faces:
            a, b, c = points[i], points[j], points[n]
            area = _turn(a, b, c)
            if area <= 1e-9:
                continue
            near = set().union(*(self.cells.get(cell, ()) for cell in _cells(a, b, c)))
            dx = ((b[2]-a[2])*(c[1]-a[1])-(c[2]-a[2])*(b[1]-a[1]))/area
            dy = ((c[2]-a[2])*(b[0]-a[0])-(b[2]-a[2])*(c[0]-a[0]))/area
            # 两平面之差的极值必在交叠多边形顶点上。留十分之一毫米压合。
            h = min(lift[i], lift[j], lift[n])
            for tri in near:
                poly = _inside(tri, a, b)
                if poly:
                    poly = _inside(poly, b, c)
                if poly:
                    for x, y, z in _inside(poly, c, a):
                        h = max(h, z-a[2]-(x-a[0])*dx-(y-a[1])*dy-.01)
            for u, v in ((i, j), (j, n), (n, i)):
                lift[u] = max(lift[u], h)
                if flex:
                    edges.add((min(u, v), max(u, v)))
        if not flex:
            return [max(lift)]*len(points)
        # 由支点向两侧托起相邻的薄片，菜帮比熟叶更难弯。
        links = [(i, j, flex*hypot(points[i][0]-points[j][0], points[i][1]-points[j][1]))
                 for i, j in sorted(edges)]
        for i, j, drop in links:
            lift[j] = max(lift[j], lift[i]-drop)
        for i, j, drop in reversed(links):
            lift[i] = max(lift[i], lift[j]-drop)
        return lift


def _leaf(k, top, name, center, angle, rows, cols, section, flex, rough, scale=(1., 1.)):
    """同一张弯片的正背面共用采样位置，沿剪口封边。"""
    points, faces, tints, thickness = [], [], [], []
    size = cols+1
    for i in range(rows+1):
        for j in range(size):
            u, v, z, depth, color = section(i/rows, 2*j/cols-1)
            x = center[0]+u*cos(angle)-v*sin(angle)
            y = center[1]+v*cos(angle)+u*sin(angle)
            points.append((x, y, z))
            thickness.append(depth)
            tints.append(color)
            if i and j:
                n = len(points)-1
                faces.extend(((n-size-1, n-1, n), (n-size-1, n, n-size)))
    # 最外侧的撕口也要在平底之内，给整盘菜落定时的惯性预留空隙。
    reach = max(hypot(x/scale[0], y/scale[1]) for x, y, _ in points)
    room = 7.75-.35*max(scale)/min(scale)
    if reach > room:
        points = [(x*room/reach, y*room/reach, z) for x, y, z in points]

    lift = top.support(points, faces, flex)
    count = len(points)
    upper = [(x, y, z+h+d) for (x, y, z), h, d in zip(points, lift, thickness)]
    lower = [(x, y, z+h) for (x, y, z), h in zip(points, lift)]
    colors = dict(zip(upper+lower, tints+tints))
    side = list(range(0, count-size, size)) + list(range(count-size, count-1))
    side += list(range(count-1, cols, -size)) + list(range(cols, 0, -1))
    back = [(a+count, c+count, b+count) for a, b, c in faces]
    walls = [(a, a+count, b+count, b) for a, b in zip(side, side[1:]+side[:1])]
    part = k.mesh(name, upper+lower, faces+back+walls, lambda *p: colors[p], rough=rough)
    top.add(part)
    return part


def _drop(top, part):
    lift = top.support(part.verts, ((a, c, b) for a, b, c in part.faces))[0]
    part.verts = [(x, y, z+lift) for x, y, z in part.verts]
    top.add(part)


def _peppers(k, rng, top, spots, size):
    for x, y in spots:
        with k.place((x, y, 0.), scale=(size, 1.23, 1.2)):
            _drop(top, _chilli(k, rng, 0., 0.))


def _garlic(k, rng, top, spots):
    # 刀背拍碎再粗剁，蒜粒有大小不一的平断面和浸了酱汁的棱角。
    for x, y, count in spots:
        for _ in range(count):
            r, a = rng.random()**.57*.94, rng.random()*tau
            cx, cy = x+r*cos(a), y+.66*r*sin(a)
            size = rng.uniform(.135, .232)
            shade = rng.uniform(-.2, .19)

            def cut(u, v):
                w, h = ((0., -.48), (.94, -.4), (1., .44), (0., .71))[round(v*3)]
                d = size*w*rng.uniform(.78, 1.22)
                return 1.17*d*cos(tau*u)+size*.19*h, d*sin(tau*u), size*(h+w*rng.uniform(-.16, .2))

            def soaked(u, v, z):
                return k.mix("c25e08", "fff3ac", .55+shade+.52*z/size+.11*sin(18*u-22*v))

            with k.place((cx, cy, 0.), rot=(0., rng.uniform(-.32, .32), a)):
                _drop(top, k.grid("蒜蓉", 5, 3, cut, soaked, rough=.24))


def _torn(k, rng, top, center, angle, green):
    phase = tau*rng.random()
    length, width = rng.uniform(3.36, 4.53), rng.uniform(1.21, 1.77)
    skew = rng.uniform(-.36, .43)
    curl = rng.choice((-1, 1))
    tip = k.mix("f7cb4c", "4ca811", green)
    heart = k.mix("fff3c5", "ddf575", green)

    def torn(t, v):
        u = 2*t-1
        bite = sin(16*t+phase+v)+.55*sin(36*t-2*v+phase)
        rib = exp(-34*(v-.21*sin(4*t+phase))**2)
        vein = max(0., sin(17*t-4*abs(v)+phase))**3
        spread = 1-.21*u**4+.15*sin(5*t+phase)+.13*u*curl
        spread += .163*sin(17*t+phase)*v+.07*cos(31*t-phase)
        y = width*v*spread+.23*sin(5*t+phase)
        x = length*(t-.5)+skew*y+.092*sin(2.7*y+phase)
        # 一边向上兜汁，另一边被锅铲压出波褶。厚筋在撕口处断续变浅。
        fold = sin(5.8*t+2*v+phase)+.53*cos(11*t-5*v+phase)
        z = (.44+.26*curl*v)*v*v+.23*u*u+.171*fold+.096*bite*v*v+.111*rib
        depth = .076+.143*rib+.052*(1-green)+.021*(1-v*v)+.049*vein
        color = k.mix(tip, heart, .22+.71*rib-.21*u+.18*fold+.22*vein)
        toast = (.54*abs(u)**12+.69*v**12)*max(0., .64*bite-.41*fold+.12)
        return x, y, z, depth, k.mix(color, "a74407", toast)

    _leaf(k, top, "手撕包菜叶", center, angle, 11, 10, torn, .56, .18)


def torn_cabbage(k: Kitchen):
    k.plate()
    _sauce(k, "包菜锅汁", 6.68, .042, "7f2806", "ea8230")
    top, rng = _Bed(), Random(8343)
    # 底下先垫一铲脆叶，收锅时几片带绿边的大叶子翻在上面。
    for radius, count in ((5.27, 11), (2.64, 6), (0., 1), (4.44, 9), (1.97, 4)):
        start = tau*rng.random()
        for i in range(count):
            a = start+tau*i/count
            r = radius+rng.uniform(-.27, .27)
            _torn(k, rng, top, (r*cos(a), r*sin(a)), a+rng.uniform(.83, 2.37), rng.random())
    _peppers(k, rng, top, [(-4.9, .76), (.57, 3.7), (4.22, -3.2)], 1.32)
    for x, y, turn, green in ((-2.41, -3.86, -.66, .88), (1.05, -4.26, .41, .19),
                              (3.67, -.13, -.77, .96), (-2.13, 1.57, .9, .23),
                              (.96, 1.89, .26, .84), (-.53, -.99, -.37, .37)):
        _torn(k, rng, top, (x, y), turn, green)
    _peppers(k, rng, top, [(-4.36, -3.72), (-1.74, .51), (2.53, 2.56), (1.79, -2.56)], 1.48)
    _garlic(k, rng, top, [(-2.26, -.28, 3), (2.7, 1.29, 4), (1., -4.12, 3)])


_OVAL = (1.19, .91)


def _romaine(k, rng, top, x, y, turn, length, width, bow, pale):
    phase = rng.random()*tau

    def blade(t, v):
        # 根部只留一条白梗，主脉向叶尖收窄，左右侧脉斜伸到卷起的绿边。
        fan = .26*(1-t)+.93*sin(pi*t)**.63*(.36+.89*t)+.09*t
        vein = 39*t-4.3*abs(v)+phase
        ripple = sin(vein)+.46*sin(1.67*vein+v)
        frill = t**.6*v**2
        side = width*fan*v*(1+.101*frill*ripple)
        a = length*(t-.5)+.09*side*sin(6*t+phase)-.07*side*side*t
        b = side+bow*sin(pi*t)+.18*sin(8*t+phase)
        spine = exp(-(v/(.44-.34*t))**2)
        fold = .77*sin(9*t+phase+2*v)+.28*cos(16*t+3*v+phase)
        z = (.21+.58*fan)*v*v+.16*spine+.29*fold+.24*frill*ripple+.47*v*sin(4*t+phase)
        vein_light = max(0., sin(vein))**4
        depth = .059+.25*(1-t)*spine+.059*(1-t)+.026*fan+.091*vein_light*fan
        tone = k.mix("054b11", "86df20", .77-t*.69+.17*pale+.15*fold+.17*ripple)
        light = (1.07*spine+.34*vein_light)*(1-t)**.59+.68*(1-t)**4
        return a, b, z, depth, k.mix(tone, "f2f6b9", light)

    return _leaf(k, top, "生菜长叶", (x, y), turn, 34, 16, blade, .53, .17, _OVAL)


def _dress(k, leaf, spots):
    # 热蒜汁沿叶槽散开，越靠近蒜末的地方挂色越深；随叶片移动，不在上方另铺平面。
    for i, (x, y, z) in enumerate(leaf.verts):
        d = min(((x-a)/1.3)**2+((y-b-.25*(x-a))/.63)**2 for a, b, _ in spots)
        coat = exp(-1.16*d)*(.94+.31*sin(6*x+2*y)+.25*cos(8*y+z))
        leaf.colors[i] = k.mix(leaf.colors[i], "934009", coat)


def garlic_lettuce(k: Kitchen):
    with k.place(scale=(*_OVAL, .86)):
        k.plate()
        _sauce(k, "蒜香豉汁", 6.85, .064, "461504", "ca6c1b")
    top, rng = _Bed(), Random(8052)
    spots = [(-4.5, -2.22, 8), (-2.52, 1.76, 9), (-1.63, -.43, 16),
             (.58, -2.5, 13), (1.67, .34, 15), (2.9, 3., 6),
             (-.71, 2.93, 7), (3.3, -1.75, 8), (4.4, 1.1, 6)]
    # 顺长碟搭成扇面，浅白脆梗朝左前方，外层叶片伏在两边。
    for leaf in ((-.7, 3.42, .12, 11.1, 1.88, .45, .3), (.6, -3.61, .24, 11.8, 1.87, -.34, .08),
                 (-.3, -1.91, .14, 14.49, 2.3, -.43, .5), (-.46, 1.76, .16, 14.02, 2.1, .35, .57),
                 (.26, .07, .21, 15.74, 2.31, -.2, .18), (.27, 2.34, .19, 12.63, 2.22, -.18, .48),
                 (.34, -2.33, .33, 13.37, 2.21, -.57, .36), (-.67, -.13, .29, 14.1, 2.18, .28, .77),
                 (.76, .03, .18, 12.64, 1.86, -.34, .6)):
        _dress(k, _romaine(k, rng, top, *leaf), spots)
    _garlic(k, rng, top, spots)


def _stalk(k, rng, top, center, angle):
    length, width = rng.uniform(2.45, 3.54), rng.uniform(.81, 1.27)
    tilt = rng.choice((-1, 1))*rng.uniform(.29, .61)
    phase = rng.random()*tau

    def cut(t, v):
        u = 2*t-1
        y = width*v*(1+.18*u-.098*u**6)+.168*sin(3*t+phase)
        x = length*(t-.5)+y*tilt-.112*u*v*v+.144*t**4*sin(4*v+phase)
        ridge = cos(11.5*v+.55*t+phase)
        z = .31*v*v+.057*ridge+.074*sin(4*t+phase)+.127*u*v
        edge = max(u**6, v**4)
        # 刀口向外削薄，未切断的白筋顺着弧面延伸到透金的薄端。
        depth = (.485+.054*ridge-.147*t)*(1-.33*v**4-.53*t**5)
        pale = k.mix("ffdfa1", "ffffef", .57+.31*ridge+.18*sin(3*t+phase))
        gold = .017+.28*edge+.28*t**4+.09*max(0., -ridge)
        return x, y, z, depth, k.mix(pale, "df750a", gold)

    _leaf(k, top, "斜刀白菜帮", center, angle, 8, 10, cut, .39, .18)


def _heart(k, rng, top, center, angle):
    length, width = rng.uniform(2.68, 3.66), rng.uniform(.98, 1.53)
    phase = rng.random()*tau
    gold = k.mix("ffe879", "c9d23b", .49*rng.random())

    def crimp(t, v):
        curl = sin(16*t-3*v+phase)
        wave = cos(8*v+4*t+phase)
        b = width*v*(.65+.38*t+.137*sin(16*t+phase))+.24*sin(4*t+phase)
        a = length*(t-.5)+.132*sin(3.2*b+phase)
        z = .17*wave+.151*curl+.18*v*v+.126*v*sin(8*t+phase)
        depth = .088+.09*exp(-12*v*v)*(1-t)+.041*max(0., wave)
        tint = k.mix(gold, "fff4b9", .58*(1-t)-.28*curl+.24*wave)
        return a, b, z, depth, k.mix(tint, "d8750c", .16+.36*max(0., curl*wave))

    _leaf(k, top, "黄心白菜叶", center, angle, 10, 9, crimp, .58, .19)


def vinegar_cabbage(k: Kitchen):
    k.plate()
    _sauce(k, "琥珀醋芡", 7.26, .081, "9c3103", "ffad29")
    top, rng = _Bed(), Random(4857)
    for radius, count in ((5.16, 12), (2.77, 7), (0., 1), (4.36, 9), (1.99, 5)):
        start = tau*rng.random()
        for i in range(count):
            a = start+tau*i/count
            r = radius+rng.uniform(-.38, .34)
            piece = _stalk if i % 2 else _heart
            piece(k, rng, top, (r*cos(a), r*sin(a)), a+rng.uniform(.61, 2.94))
    for x, y, turn in ((-4.45, -.21, .93), (3.74, 1.66, -.68), (-2.31, 2.68, .28),
                       (1.79, -3.59, -.76), (-1.64, -2.47, -.41), (.12, .47, .82)):
        _stalk(k, rng, top, (x, y), turn)
    for x, y, angle in ((2.79, -.68, 1.9), (-1.95, .37, .63), (-2.94, -3.44, .18),
                        (.94, 2.57, -.71), (.15, -1.36, .32)):
        _heart(k, rng, top, (x, y), angle)
    _peppers(k, rng, top, [(-4.53, -2.5), (2.85, -1.93), (-1.49, 1.29), (1.68, 2.88),
                           (5.13, .37), (-3.89, 3.77), (-.46, -3.01)], 1.07)
